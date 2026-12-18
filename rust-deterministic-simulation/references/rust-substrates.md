# Rust substrates for DST

Concrete mechanics: what to use for virtual time, deterministic scheduling,
seeded randomness, and how to structure injection.

## Contents

- Choosing a substrate by system shape
- Synchronous systems
- Tokio systems
- Simulator crates
- Seeded randomness (a correctness trap)
- Structuring injection

## Choosing a substrate by system shape

The heaviest mistake here is adopting an async runtime to get determinism a
system does not need. Check the shape first.

| System shape | Substrate |
|---|---|
| **Synchronous**, no async runtime | No runtime needed. Inject `Clock` + `Rng`, drive steps in a loop. This is the easiest case by far — do not complicate it. |
| **Tokio**, single-node, time-dependent | `tokio::time::pause()` / `start_paused = true` for virtual time, on the existing runtime. |
| **Tokio**, multi-node, needs network faults | `turmoil` (simulated network for tokio) or `madsim` (replaces the runtime, deterministic scheduler + network). |
| **Concurrency-bug hunting** in a large state space | `shuttle` — randomized schedule exploration, where loom is exhaustive but bounded. |

## Synchronous systems

Most systems people want to simulate are not async, and for these DST is
straightforward: there is no scheduler to make deterministic. Inject a clock and
an RNG, step the system from the plan, run the oracle after each step. Nothing
else is required, and adding an async runtime to gain determinism you already
have is a large cost for nothing.

## Tokio systems

Tokio provides virtual time directly:

```rust
#[tokio::test(start_paused = true)]
async fn simulated() {
    // Time does not advance on its own. When every task is idle, tokio
    // auto-advances to the next timer deadline, so a simulated hour costs
    // microseconds.
    tokio::time::advance(Duration::from_secs(3600)).await;
}
```

Two caveats:

- **Virtual time is not a deterministic scheduler.** Paused time removes timing
  nondeterminism; it does not make task polling order reproducible. Use the
  `current_thread` runtime to narrow it, and understand that ordering is still
  not seeded. For scheduling determinism you need `madsim`.
- **Only tokio's own timers are virtualized.** A `std::thread::sleep` or a direct
  `SystemTime::now()` bypasses it entirely.

## Simulator crates

**`madsim`** — replaces the tokio API surface with a deterministic
implementation: seeded scheduler, simulated network with configurable latency
and partitions, node kill/restart. Compiles on stable. The heaviest option and
the most complete; it requires your code to build against madsim's API under a
cfg, which is a real but bounded porting cost.

**`turmoil`** — from the tokio project. Simulates the network (latency,
partitions, message loss) for tokio applications without replacing the whole
runtime. Lighter than madsim; correspondingly less control over scheduling.

**`shuttle`** — randomized concurrency testing. Where loom exhaustively explores
a small state space, shuttle samples a large one using probabilistic
concurrency testing. Use it when loom cannot finish.

**Whole-runtime alternatives.** Research and pre-1.0 runtimes exist that build
determinism in at the core, sometimes with virtual time and trace replay as
first-class features. Evaluate them with clear eyes:

- Do they require a pinned nightly? Pinning production code to a dated nightly
  for a testing benefit is a standing tax, and nightly pins rot.
- Does adopting them mean porting production code onto a new runtime? That is a
  disproportionate risk for a test capability, and it is the wrong trade unless
  you wanted the runtime's other guarantees anyway.
- Do they solve *your* nondeterminism? If the system is synchronous, or if the
  nondeterminism is clock and RNG rather than task scheduling, an async runtime
  solves a problem you do not have.

Check the license before adopting: non-standard riders appear in this space and
are easy to miss.

## Seeded randomness (a correctness trap)

**`rand::rngs::StdRng` is not guaranteed reproducible across `rand` versions.**
Its underlying algorithm may change in a new release, which silently invalidates
every recorded seed and every committed regression plan — exactly when you most
need them to still mean something.

Use an explicitly named algorithm instead:

```rust
use rand_chacha::ChaCha8Rng;
use rand::SeedableRng;

let mut rng = ChaCha8Rng::seed_from_u64(seed);
```

`rand_pcg` is another reasonable choice. The requirement is that the algorithm
is named and stable, not that it is cryptographic — simulation needs
reproducibility, not unpredictability.

Also:

- **Pin the RNG crate version** and treat a bump as a breaking change to the
  seed corpus. The digest test from the determinism contract will catch it.
- **Derive per-component streams** from the run seed (`seed_from_u64(hash(seed,
  "network"))`) so adding a component does not renumber everyone else's draws
  and invalidate existing seeds.
- **Never** use `thread_rng()`, `rand::random()`, or entropy-seeded construction
  anywhere the plan can observe.

## Structuring injection

Take capabilities as parameters rather than reaching for globals:

```rust
pub struct Sim<C: Clock, R: Rng> {
    clock: C,
    rng: R,
}
```

- **Avoid a global "current clock".** It is a hidden channel and it prevents
  running independent simulations in parallel within one process, which you will
  want once a campaign is millions of seeds.
- **Generic parameters over trait objects** where it is on a hot path; a campaign
  runs the injection points constantly.
- **Production supplies the real implementation**, so the injected path is the
  only path and there is no untested branch. A `#[cfg(test)]` clock means
  production runs code the simulation never exercised.
- **Make the trait minimal.** `now_millis()` is easier to implement
  deterministically than a full `SystemTime` surface, and a small trait is a
  small thing to keep honest.
