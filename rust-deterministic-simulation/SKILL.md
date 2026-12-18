---
name: rust-deterministic-simulation
description: Build and operate deterministic simulation testing (DST) for Rust systems - seeded scenario generation, fault injection, virtual clocks, oracles, shrinking, and seed replay. Use when a system needs testing as a whole rather than a function at a time, when a failure is flaky or will not reproduce, when adding fault injection or crash testing, when building or reviewing a simulator or scenario harness, when a test depends on wall-clock time or randomness, when asked to make a test reproducible, or when a simulation passes but catches nothing.
---

# Deterministic simulation testing for Rust

DST runs the **real system** against a simulated environment: injected clock,
injected randomness, injected I/O and faults, all driven from one seed. A seed
reproduces a run exactly, so a failure found on run 4,000,000 is debuggable.

Its distinctive value is closing the model-code gap. A model checker explores a
*transcription* of your system; DST exercises the code that ships. It trades
exhaustiveness for fidelity — it will not visit every state, but every state it
visits is real.

**Route here** when the unit under test is a whole system under adverse
conditions. For one process's threads and memory orderings use loom; for a
message-passing protocol use a model checker; for one function's input domain
use property testing or a verifier. See the rust-formal-verification skill.

## The architecture: generate, plan, drive

Do not write a simulator as one loop that does everything. Split it in three,
because the split is what makes determinism auditable and lets one plan drive
several substrates.

```
(seed, profile) --> Generator --> Plan --> Driver --> Outcome --> Oracle
                    (pure)       (data)   (effects)            (verdict)
```

**Generator — pure and side-effect free.** Consumes `(seed, profile)` and emits
a plan. It must never touch disk, spawn a process, open a socket, or link the
real system. It tracks only enough *abstract* model state to emit valid
operations: which objects exist, which are in flight, a logical epoch counter.
Small enough to reason about, hostile enough to reach the interleavings you
fear.

**Plan — inert, serializable data.** A list of steps. Because it is data it can
be printed, diffed, committed to the repo as a regression, and replayed without
the generator. Give it a canonical serialization (stable field order, no
floats, no maps with unordered iteration).

**Driver — owns all effects.** Interprets the plan against a substrate.
Deliberately more than one: an in-process model driver that runs fast and
checks invariants after every step, and a faithful driver that runs the real
binary. *Build once, drive two ways.* Both consume the same plan, so both
inherit the same seed-determinism guarantee, and disagreement between them is
itself a bug signal.

**Oracle — decides.** Separate from the driver. Takes observed state and
returns a verdict, so the same oracle can judge both drivers.

The payoff for the split: the generator can be proven deterministic on its own
(hash its output), and fault *selection* stays separate from fault
*implementation*. The generator names `FP_COMMIT_BETWEEN_CAS_OPS`; arming that
failpoint is the driver's job.

## The determinism contract

This is where DST actually fails. A simulator that is 99% deterministic is worth
much less than one that is 100%, because the 1% destroys replay exactly when you
need it.

State the contract explicitly in the generator's module docs: **byte-identical
output for a given `(seed, profile)`, across runs and across machines.** Then
enforce it. The full source list and detection recipes are in
[references/determinism-contract.md](references/determinism-contract.md); the
headlines:

- No `HashMap`/`HashSet` iteration. Use `BTreeMap`/`BTreeSet`.
- No wall clock. No `SystemTime::now`, no `Instant::now`.
- No unseeded randomness, no address-derived values, no `ptr as usize`.
- No PID, hostname, thread id, env var, or filesystem ordering in the plan.
- No float accumulation where ordering can differ.
- Seed every RNG explicitly from the run seed; never from entropy.

**Time must be injected all the way down, including into subprocesses.** A plan
step that shells out to a tool which stamps a timestamp is not deterministic
even if your code is. Carry a seed-derived timestamp in each step and have the
driver pin it into the child's environment.

> War story worth internalizing: a harness was fully deterministic in its own
> code, yet one seed produced two different content hashes across runs, because
> the child process embedded wall-clock time in the objects it wrote. The fix
> was a seed-derived time on every step, pinned into the child's environment.
> Until you pin time in every process the plan touches, replay is not bit-exact.

**Self-check rather than trust.** Compute a digest of the generated operation
stream and assert it in a test. When someone introduces nondeterminism, that
test fails immediately and names the culprit, instead of a simulation quietly
becoming unreplayable.

## Faults

Fault injection is what makes DST more than a randomized integration test.

Keep a **named, closed vocabulary** of fault sites rather than ad-hoc
probabilities — `FP_COMMIT_BETWEEN_CAS_OPS`, not `if rng.gen_bool(0.01)`. Named
sites are greppable, reviewable, coverable, and stable across releases, so a
seed keeps meaning the same thing.

Enumerate the sites by phase of the operation under test, and make sure the
generator can place a fault at *every* boundary. The bugs live between steps:
after the CAS but before the write, after the write but before the fsync, after
the fsync but before the ack.

Fault classes worth covering, and the oracle vocabulary to judge them, are in
[references/oracles-and-faults.md](references/oracles-and-faults.md).

## Oracles

A simulation that runs a million scenarios and asserts nothing is an expensive
way to heat a room. Decide up front what "wrong" means.

Prefer **structural properties that hold for every system of this kind** over
hand-written expected values:

- **Conservation** — nothing created or destroyed across an operation.
- **Convergence** — replicas that have seen the same set of events agree.
- **Commutativity** — order of independent operations does not change the result.
- **Idempotence** — replaying a delivered operation changes nothing.
- **Causality** — no effect observed before its cause.
- **Reachability** — committed data remains reachable; nothing is orphaned.
- **Monotonicity** — a value that must never regress does not.

Run the oracle after **every step**, not at the end of the run. A violation
caught at step 7 of 500 is a bug report; the same violation caught at the end is
an archaeology project.

## When a seed fails

1. **Capture the seed and the plan** before doing anything else. Print both on
   every failure, always, including in CI. A DST failure you cannot replay is
   worse than no failure, because it costs trust.
2. **Shrink.** Remove steps and re-run; keep the removal if it still fails.
   Minimize to the load-bearing steps — usually a handful out of hundreds. Shrink
   the fault set too, not just the operations.
3. **Promote to a named regression.** Commit the shrunk plan as a permanent test
   named for the bug it found. This is the step most teams skip, and it is what
   turns a simulator into an asset: the corpus of shrunk plans becomes a
   regression suite that grows every time the simulator earns its keep.
4. **Name the bug class.** When a shrunk plan represents a *category* (concurrent
   destroy of a live merge source, crash between CAS and write), name that class
   and add a test asserting some seed still reaches it. Otherwise a later
   generator refactor can silently stop producing that shape and nobody notices.

## Validate the simulator itself

**A passing simulation is not evidence until you have watched it fail.** This is
the same discipline as mutation-testing a proof, and it matters more here,
because a DST harness can look extremely busy while checking nothing.

**Plant defects.** Deliberately inject a known bug — delete a ref without pinning
recovery, drop an ack, skip an fsync — and assert that a *specific* oracle fires
with a *specific* violation. Keep these as permanent tests. They answer the only
question that matters about a simulator: would it notice?

Also verify:

- **Coverage of the fault vocabulary.** Assert that a campaign of N seeds reaches
  every named fault site. Sites never exercised are dead code pretending to be
  assurance.
- **Hostile-shape reachability.** Assert some seed produces each interleaving
  class you care about.
- **The determinism self-check** described above.

## Anti-patterns

**Randomness without a seed.** A test using `rand::random()` or a time-based seed
is a flaky test with extra steps. Every run takes a seed; every failure prints it.

**A simulator that only tests the happy path.** If the fault vocabulary is empty
or never fires, this is an integration test. Faults are the point.

**Asserting at the end only.** Late detection turns a precise failure into a
forensic exercise.

**Wall-clock sleeps.** `sleep(100ms)` in a simulation is both slow and
nondeterministic. Advance a virtual clock instead; a simulated hour should cost
microseconds.

**Letting the generator touch the real system.** The moment the generator reads
real state, plans stop being reproducible data and the architecture collapses.

**A growing pile of un-shrunk failing seeds.** Un-shrunk seeds do not get fixed.
Shrink on discovery, while the context is fresh.

**Confusing DST with a model checker.** DST samples; it does not prove. Do not
claim a property "holds" because a simulation did not violate it in ten million
runs. Say what it is: a large amount of adversarial evidence.

## Rust substrates

Concrete mechanics — virtual time under tokio, simulator crates, seeded RNG
choices, and how to structure injection traits — are in
[references/rust-substrates.md](references/rust-substrates.md).
