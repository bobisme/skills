# The determinism contract

A simulator is only as valuable as its replay. This file is the checklist of
nondeterminism sources, how to detect them, and how to enforce the contract.

## Contents

- Sources of nondeterminism, by likelihood
- Injecting the sources you control
- Crossing process boundaries
- Detecting drift
- Auditing an existing harness

## Sources of nondeterminism, by likelihood

Ordered by how often they are the actual culprit.

**1. Hash map iteration.** `HashMap`/`HashSet` iterate in an order seeded per
process by `RandomState`. Any plan built by iterating one differs run to run.
Use `BTreeMap`/`BTreeSet` everywhere in the generator and in any structure whose
traversal order reaches output. If a `HashMap` is needed for lookup speed,
collect to a `Vec` and sort before iterating.

**2. Wall clock.** `SystemTime::now()`, `Instant::now()`, `chrono::Utc::now()`.
Every one is a replay break. Inject a clock; see below.

**3. Unseeded randomness.** `rand::random()`, `thread_rng()`, `ThreadRng`, and
anything defaulting to entropy. Thread every RNG from the run seed.

**4. Address- and identity-derived values.** `ptr as usize`, `Arc::as_ptr`,
default `Hash` of a pointer, `std::process::id()`, thread ids, `TypeId` ordering.
These vary per run even with identical inputs.

**5. Filesystem ordering.** `read_dir` returns entries in filesystem order, which
differs across machines and filesystems. Collect and sort. Also: temp directory
names, inode numbers, and `mtime` with filesystem-dependent granularity.

**6. Concurrency.** Thread scheduling, `select!` across ready branches, work
stealing, channels with multiple ready senders. Either remove real concurrency
from the simulation (drive steps sequentially) or use a runtime that schedules
deterministically from the seed.

**7. Floating point accumulation.** Summing in a different order gives different
results. Avoid floats in plans and in any value an oracle compares exactly.

**8. Environment.** Env vars, locale, `TZ`, hostname, user, CPU count, available
memory — anything a code path branches on. Pin or inject each one the system reads.

**9. Allocator and capacity.** `Vec::with_capacity` growth patterns are stable,
but `HashMap` capacity interacts with hashing; iteration order can change with
capacity even with a fixed hasher. Another reason to prefer `BTree*`.

## Injecting the sources you control

Put the nondeterministic capability behind a trait, take it as a parameter, and
supply a deterministic implementation in simulation and a real one in production.

```rust
pub trait Clock: Send + Sync {
    fn now_millis(&self) -> i64;
}

pub trait Rng: Send {
    fn next_u64(&mut self) -> u64;
    /// Percentage hit test, for fault probability.
    fn hit_rate_percent(&mut self, percent: u8) -> bool;
}
```

Guidance:

- **Pass them in; do not reach for a global.** A global "current clock" is a
  hidden channel and defeats running simulations in parallel within one process.
- **Derive per-component seeds from the run seed**, so adding a component does
  not renumber every other component's stream. A stable derivation such as
  `hash(run_seed, component_name)` keeps existing seeds meaningful.
- **Model clock disagreement, not just clock advance.** Real nodes disagree. A
  simulated clock worth having carries per-node `skew` (constant offset) and
  `drift` (parts per million), plus a `freeze` control for testing stalls. Bugs
  that only appear when two nodes disagree about ordering are invisible to a
  single shared clock.
- **Advance time explicitly at step boundaries**, so time is a function of the
  plan rather than of execution speed.

## Crossing process boundaries

Your process being deterministic is not enough. Anything the plan invokes must
also be pinned.

- **Child processes** inherit wall clock and entropy. Pass the step's seed-derived
  time into the environment the child reads, and any seed the child uses.
- **Tools that stamp timestamps into their output** — version control, archivers,
  anything writing content-addressed objects — will produce different bytes per
  run. If the child embeds time in a hash, replay is not bit-exact until you pin
  it. Non-decreasing timestamps across the plan keep such tools happy.
- **Network and DNS** must be simulated or stubbed; real resolution is
  nondeterministic in both result and latency.

## Detecting drift

Do not trust the contract, test it.

**Digest the generated stream.** Hash the canonical serialization of the plan
for a fixed `(seed, profile)` and assert the constant in a test:

```rust
#[test]
fn default_profile_op_stream_digest_is_stable() {
    assert_eq!(op_stream_digest(&ConditionProfile::default()), 0x9C3F_...);
}
```

When someone introduces a `HashMap` iteration, this fails on the next run and
names the file. Without it, the harness silently becomes unreplayable and you
discover it the day you need to reproduce a failure.

Use a stable hash you control (FNV-1a, or any explicit implementation) rather
than `DefaultHasher`, whose output is not guaranteed stable across releases.

**Run the same seed twice in CI** and diff the full outcome, not just pass/fail.
Cheap, and catches drift the digest misses because it lives in the driver rather
than the generator.

**Run on two different machines.** Architecture and filesystem differences surface
nondeterminism that one machine hides.

## Auditing an existing harness

To assess whether a harness is genuinely deterministic:

1. `grep` for the offenders: `HashMap`, `HashSet`, `now()`, `thread_rng`,
   `random()`, `read_dir`, `process::id`, `as usize` on pointers.
2. Check whether a seed is printed on failure. If not, replay was never exercised
   and the contract is almost certainly already broken.
3. Run one seed twice and diff. Then run it on another machine and diff again.
4. Look for a digest test. Its absence is the strongest signal that determinism
   is assumed rather than enforced.
