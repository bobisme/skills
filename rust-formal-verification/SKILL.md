---
name: rust-formal-verification
description: Choose and apply the right Rust correctness tool - Kani, Verus, loom, Stateright, proptest, cargo-fuzz or cargo-mutants - and prove the result is not vacuous. Use when deciding how to establish a Rust property, when asked to prove or verify behavior, when writing or reviewing a Kani/Verus/loom/Stateright harness, when a bounded harness should become unbounded, when writing loop invariants or function contracts, when checking for data races, missed wakeups or memory-ordering bugs, when assessing whether tests or proofs actually catch anything, or when asked whether to adopt a verifier.
---

# Rust formal verification: routing and discipline

Picking the wrong tool wastes hours and often yields a weaker guarantee than the
cheap option would have. Route first, prove second, then attack your own result.

## Step 1: route on the property, not on the tool

Answer these in order. Stop at the first that decides.

### Q1. Is the property about concurrency, ordering, or time?

"Eventually X", "every parked waiter wakes", "no reordering loses an update",
"linearizable", "no deadlock", "no missed wakeup", "no torn read under relaxed
ordering".

No function contract can state these. A Kani harness or a Verus `ensures`
describes the values of one call, not a schedule or an infinite run, so trying
to put "eventually" in a contract fails slowly and looks like a skill problem
when it is a category error.

Verus *can* prove temporal properties, but only about a **model**: behaviors
as `spec_fn(nat) -> S`, "eventually" and "infinitely often" as quantifiers, and
a separate refinement proof that the code implements the model. That is a
substantial project, not a harness. Use the tools below unless the property
must be *proved* for every execution rather than checked over explored ones;
then see the temporal section of [references/verus.md](references/verus.md).

Route by **scope**:

| Scope | Tool | What it covers |
|---|---|---|
| **One process**: atomics, `Mutex`, `Arc`, wakers, memory ordering | **loom** | Exhaustively permutes thread interleavings *and* memory orderings under the C11 model, against the real types. See [references/loom.md](references/loom.md). |
| **Many nodes**: message passing, partitions, duplication, protocol behavior | **Stateright** | Explores a model of the protocol under network faults; checks safety, liveness and linearizability. See [references/stateright-and-lightweight.md](references/stateright-and-lightweight.md). |
| **The whole real system under faults**, or reproducing a flaky failure | **Deterministic simulation testing** | Runs the actual system against an injected clock, RNG, network and scheduler, with seeded replay. A different activity from routing one property: use the `rust-deterministic-simulation` skill. |

The common mistake is sending single-process concurrency to Stateright. A waker
registry guarded by an `Arc<Mutex<..>>` is a **loom** question: loom checks the
real code, where a Stateright model of it would only check a transcription of it.

Reach for Stateright when the property is genuinely about *messages between
peers*, not about threads sharing memory.

### Q2. Does the property decompose from a single-step contract?

**The most commonly missed step. It frequently removes the need for a deductive
verifier entirely.**

Many "holds over any sequence" properties are a single-step postcondition plus
transitivity. Discharge the general claim on paper from a per-call property
before reaching for a heavyweight tool.

The test: **write the loop invariant you would need. If it is only the
conjunction of per-step postconditions, the property decomposes.**

Worked example, a monotone counter with `advance(&mut self, to)`:

- Prove once, single call, over the **full input domain**: `after >= before`, and `after >= to`.
- "Never regresses across any sequence" then follows by transitivity of `>=`. There is no inductive content beyond that.
- A deductive verifier will prove the N-step version happily, but its loop invariant will be pure bookkeeping. That is the signal the property decomposed and the tool was unnecessary.

Decomposes: prove the single step (Kani is ideal here, O(1) over the full domain)
and record the composition argument in a comment beside the harness.

Does **not** decompose when the invariant needs a genuinely new relation: a
running checksum, an accumulator tied to consumed input, a rebuilt index matching
a source of truth, a rank or balance invariant. Continue to Q3.

### Q3. What bounds the loops in the code under test?

| Loop bound comes from | Route to | Why |
|---|---|---|
| **The data type** (LEB128 needs 10 groups for a u64, a fixed-size array, `u32::BITS`) | **Kani** | The unwind bound is *complete*, not an approximation: CBMC proves no further iteration is reachable. |
| **Heavy bit manipulation** (masks, shifts, packing) | **Kani** | CBMC bit-blasts natively at zero proof cost. This is the *worst* case for SMT deductive verifiers, which need an inductive invariant **and** a bitvector-to-integer bridge at once. |
| **The runtime** (a committer advancing forever, a server loop, unbounded input) | **Verus** | Kani cannot express it. It emits `unwinding assertion loop 0` and FAILS; the only way to green it is to weaken the theorem with `kani::assume(n <= K)`. |
| **Nothing** (no spec yet, hunting crashes or UB) | **cargo-fuzz** | Needs no specification, and explores the real binary including unsafe and FFI. |
| Cheap to state, expensive to prove, low cost of being wrong | **proptest** | Sampling is frequently the correct engineering answer. Say so rather than escalating by reflex. |

**Mixed shapes.** Bit manipulation inside a runtime-bounded loop is the hard case:
Verus for the loop, plus bitvector reasoning inside it. Verus can do this via
`assert(..) by (bit_vector)`, but expect the most expensive proof you will write,
and check first whether Q2 lets you avoid it.

## Step 2: prove it

Load the reference for the routed tool before writing code. Each has non-obvious
syntax that otherwise costs iterations to rediscover.

- [references/kani.md](references/kani.md)
- [references/verus.md](references/verus.md)
- [references/loom.md](references/loom.md)
- [references/stateright-and-lightweight.md](references/stateright-and-lightweight.md) covers Stateright, proptest, cargo-fuzz and Lean

## Step 3: attack the result, because a green check is not evidence

**Never report a property as proven without first making the tool fail.**
Verification passes vacuously in ways that are invisible in the output.

1. **Mutation test.** Break the code the property is about: remove a guard, flip a
   comparison, introduce an off-by-one. Confirm the tool goes red. If it stays
   green, the harness is not testing what its name claims.

   For a **test suite**, automate this with `cargo mutants`, which generates the
   mutations and reports which ones no test catches. A surviving mutant is a
   precise, actionable gap.

   For a **proof harness**, do it by hand. `cargo mutants` drives `cargo test`; it
   will not run Kani or Verus, so a surviving mutant under a verified function
   means only that no *test* caught it, which says nothing about the proof. Mutate
   the source, rerun the verifier, and confirm it fails.
2. **Confirm the harness references the code under test.** A proof file that never
   imports the module, or a harness that rebuilds a simplified copy inline,
   verifies happily and means nothing.
3. **Check for a vacuous precondition.** An unsatisfiable `requires`, or a
   self-contradicting `kani::assume`, makes every postcondition provable. If a
   proof succeeded suspiciously fast, assert `false` in the body: it must FAIL.
   If it succeeds, the preconditions are unsatisfiable and the proof is empty.
4. **Delete each contract clause in turn.** A clause removable without breaking
   any caller is redundant. This routinely reveals several separate harnesses
   encoding one fact.
5. **Check for escape hatches.** Run `cargo verus focus -- --no-cheating` (not
   `verify`, which also applies the flag to `vstd`). Any `assume`,
   `admit`, `external_body` or `assume_specification` it reports is trusted, not
   proven. Remove it, or list it as the trusted surface with a justification.

## Anti-patterns

**A hand-unrolled fold presented as a general claim.** A harness named
`three_step_fold_is_monotone` that unrolls three calls does not prove
monotonicity. Either prove the single step over the full domain and record the
composition argument (Q2), or prove it unbounded in Verus. Never leave a name
that implies more than the harness delivers.

**Reflexively upgrading a documented bound.** A deliberate bound with a stated
justification, such as "positions at most 2^40, roughly 35 years of continuous
writes at 1M events/sec", is good engineering rather than a deficiency.
Converting it to an unbounded proof costs real effort for coverage the author
consciously and correctly declined. Leave it, and leave the justification intact.

**Adopting a verifier for a single harness.** Each tool is ongoing maintenance:
idioms, upgrades, solver quirks. Adopt one when several properties genuinely fail
the Q2 decomposition test. Until then, record the gap in a comment.

**Reaching for Lean to prove Rust.** Lean proves things about a Lean model, not
about the Rust that ships, which reintroduces the model-code gap these tools exist
to close. Keep Lean for deep mathematics where mathlib carries real weight, and
for metatheory whose deliverable is a kernel-checked proof. Never use it as a
substitute for a verifier that attaches to the running code.

**Optimizing for solver time.** Across these tools solver time is typically
sub-second and broadly comparable. The real cost is human proof-engineering
iterations. Optimize for that.

## On Creusot

Creusot is a capable alternative to Verus: four auto-selected provers, and
comparable raw-pointer and concurrency support via `Perm`/`PermCell`. Both tools
now take specs as attributes on ordinary Rust. This skill routes to Verus anyway,
for reasons specific to agents:

- **Failure messages.** Verus names each failing clause by line. Creusot names
  only the enclosing function (`Goal Coma.vc_f: ✘`). Its clause-level view is
  ANSI color that it prints only to a real terminal.
- **Stuck goals.** Creusot's documented path for a stuck goal is the Why3 IDE,
  which an agent cannot open. Verus offers `by (bit_vector)`,
  `by (nonlinear_arith)` and `assert .. by`, which an agent can type.
- **Scope.** Verus verifies only what you mark. Creusot verifies every function
  in the crate unless it is excluded with `#[trusted]`: one `async fn` anywhere
  aborts the whole run, and unannotated arithmetic fails as a proof goal.

Prefer Creusot only when a human will drive the proof interactively, or when it
is already installed and Verus is not.

## Confidence

The Q3 routing rule was derived from two measured cases that fall cleanly on
opposite sides: a monotone watermark (runtime-bounded, trivial in Verus,
impossible in Kani) and a LEB128 varint round-trip (type-bounded and bit-heavy,
trivial and complete in Kani, not closed in Verus after several attempts). Treat
it as a strong default with the reasoning exposed, not as a law. If a case does
not fit the table, reason from the underlying question: can the tool see every
execution, and does the property need an inductive invariant?
