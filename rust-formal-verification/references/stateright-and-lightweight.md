# Stateright, proptest, cargo-fuzz, Lean

The tools outside the Kani/Verus axis, and the cases that belong to them.

## Contents

- Stateright: concurrency, liveness, distributed protocols
- proptest: cheap universally-quantified checks
- cargo-fuzz: no specification yet
- Lean: when to, and when not to

## Stateright

An explicit-state model checker. Write a state machine or actor system, declare
properties, and it explores the reachable state space under message reordering,
loss and duplication.

**Use it for properties about messages between peers:**

- Protocol behavior under partition, reordering, duplication or crash.
- Liveness at the protocol level: "the cluster eventually converges", "a proposal is eventually decided".
- Linearizability of a replicated object.

No function contract states these, so Kani cannot express them at all. Verus can
prove them about a model of the protocol, and can go further than Stateright by
also proving the code refines that model, at far higher cost. Prefer Stateright
unless the property must be proved for every execution rather than checked over
the explored state space.

**Boundary with loom.** Stateright is not the tool for threads sharing memory
inside one process. A missed wakeup in a waker registry, a lost update through an
`Arc<Mutex<..>>`, or a `Relaxed` that should have been `Acquire` all belong to
loom, which explores those interleavings against the *real* types. Modelling
single-process concurrency in Stateright buys a weaker result for more work,
because the model is a transcription. See [loom.md](loom.md).

Route here when the unit of concurrency is a **node exchanging messages**; route
to loom when it is a **thread touching shared memory**.

**Its weakness is the model-code gap.** A Stateright model is a separate artifact
from the shipping system, so a verified model does not prove the implementation
correct. Narrow the gap by sharing the real state-transition code between the
model and production rather than transcribing it: make the model call the same
function the server calls. When that is impossible, say plainly in the model's
docs which parts are transcribed, since those are where divergence hides.

State space explodes fast. Shrink the configuration (two or three nodes, small
value domains) before widening; a model that only checks at N=2 is still worth
far more than no model, and most protocol bugs show up at N=2 or N=3.

## proptest

Randomized universally-quantified testing. Reach for it when the property is easy
to state and the cost of being wrong is moderate.

It is frequently the correct answer, and escalating past it by reflex is a real
failure mode. A proptest that runs on every CI push and shrinks a counterexample
to a minimal case delivers more practical value than a proof that never gets
written because it was too expensive.

Escalate to Kani or Verus when: the property guards a safety invariant, the input
space has narrow failure regions random sampling will miss (exact boundary
values, specific bit patterns), or a counterexample would be catastrophic rather
than merely annoying.

## cargo-fuzz

Coverage-guided fuzzing. The right tool when there is no specification yet.

Use it to find panics, UB, memory errors, and crashes on malformed input, and
specifically to cover what you did **not** think to specify. It explores the real
binary including `unsafe` and FFI boundaries, which neither Kani nor Verus reach
in the same way.

Fuzzing and proving are complements, not alternatives. A proof covers the
property you stated; a fuzzer covers the ones you forgot. Keep fuzz targets on
anything that parses untrusted bytes, regardless of what else is proven about it.

## Lean

Use it in two cases:

- **Deep mathematics where mathlib carries real weight:** number theory,
  algebraic structure, lattice fixed points, a nontrivial combinatorial
  argument. Verus has no library comparable to mathlib.
- **When the deliverable is the proof itself:** metatheory or a semantics that
  others must be able to re-check. Lean's small kernel checks proof terms, and
  `#print axioms` lists exactly what each theorem rests on. Verus can often state
  and prove the same theorems (transition-system metatheory, refinement and
  liveness transfer all port), but it produces no proof object, only Z3's
  verdict, so there is nothing to hand an independent checker.

Do **not** use it to prove properties of Rust code. A Lean proof establishes a
fact about a Lean model that was hand-transcribed from the Rust, which
reintroduces exactly the model-code gap that Kani and Verus exist to close, and
does so with no mechanical link and no protection against the two drifting apart.
If a property is about the code that ships, it belongs in a tool that reads that
code. A Lean file that names a Rust function as its target is the clearest
signal that the proof belongs in Verus, on that function.

If a Lean tree already exists for a project and nobody is actively discharging
its obligations, it is a maintenance liability rather than an asset. Say so.
