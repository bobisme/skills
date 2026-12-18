# Verus

SMT-based deductive verifier for Rust. Proves unbounded properties, but every
property needs a hand-written contract and, for loops, an invariant. Z3 by
default.

## Contents

- Install and invoke
- Two syntaxes: attributes for code, `verus!` for logic
- Shape of a verified function
- Loops and unbounded properties
- Bitvector and nonlinear arithmetic
- Quantifiers and triggers
- Temporal properties and metatheory
- Syntax traps that cost iterations
- When a proof will not close

## Install and invoke

Prebuilt zip, no toolchain bootstrap:

```bash
curl -sL -o verus.zip https://github.com/verus-lang/verus/releases/download/release/<VER>/verus-<VER>-x86-linux.zip
unzip -q verus.zip
./verus-x86-linux/verus file.rs
```

Check `verus --version` reports a `Toolchain:` matching the active rustc.
Output is `verification results:: N verified, M errors`.

For a crate, use `cargo verus` from the same zip (the crates.io `cargo-verus` is
a placeholder):

```bash
cargo verus new --lib mycrate   # scaffolds Cargo.toml with vstd pinned
cargo verus verify              # verify; plain `cargo build` still works
```

A crate opts in with `[package.metadata.verus] verify = true`. `vstd` is pinned
to an exact dated version; treat bumping it like a toolchain bump. Add
`-- --triggers-mode silent` to hide low-confidence trigger notes.

## Two syntaxes: attributes for code, `verus!` for logic

Verus reads specs in two forms. Use both, split by what the item is:

| Item | Syntax | Why |
|---|---|---|
| Executable functions, structs, impls | `#[verus_spec(...)]`, `#[verus_verify]` | Code stays plain Rust: rustfmt, clippy and stable `cargo build` all work. |
| `spec fn`, `proof fn`, traits carrying lemmas | `verus!{}` | No attribute form exists for these. |
| Executable functions **with loops** | `verus!{}` | A loop-invariant attribute is an attribute on an expression, which breaks a plain stable `cargo build` with E0658. |

rustfmt skips `verus!` bodies; use `verusfmt` there. Keep the macro blocks small.

Code with neither form is ignored, not verified. Verified code calling it is an
error, and Verus prints the `assume_specification` line that would bridge it.
That opt-in boundary is deliberate: never paper over it with a blanket
`external_body`.

Failures in attribute form still name the exact failing clause, the same as in
`verus!`.

## Shape of a verified function

Attribute form, for executable code:

```rust
use vstd::prelude::*;

#[verus_verify]
pub struct Watermark { pub value: u64 }

#[verus_verify]
impl Watermark {
    #[verus_spec(
        ensures
            final(self).value >= old(self).value,
            final(self).value == if to > old(self).value { to } else { old(self).value },
            final(self).value >= to,
    )]
    pub fn advance(&mut self, to: u64) {
        if to <= self.value { return; }
        self.value = to;
    }
}
```

Name a return value with `r =>` at the start: `#[verus_spec(r => ensures r.value == x)]`.
Put proof hints inside executable code with `proof!{ ... }`.

In `verus!` form the same clauses sit between the signature and the body:
`pub fn advance(&mut self, to: u64) ensures ... { ... }`.

Three kinds of function:

- `fn` — executable, verified against its `requires`/`ensures`.
- `spec fn` (`pub open spec fn` to export the body) — logic only, usable in
  contracts, may be `decreases`-recursive.
- `proof fn` — a lemma. Its `ensures` is the fact it establishes; call it from
  a `proof { ... }` (or `proof!{ ... }`) block to bring that fact into scope.

Contracts propagate to callers automatically. A caller doing arithmetic inherits
the overflow obligation at the call site, which is the main advantage over a
harness-based tool.

A law every implementation must satisfy belongs on the trait, as a `proof fn`
declaration with an `ensures`. Each `impl` must then discharge it, so a new
implementation cannot silently skip the law.

## Loops and unbounded properties

In `verus!` form (see the table above for why):

```rust
let mut i: usize = 0;
while i < targets.len()
    invariant
        0 <= i <= targets@.len(),
        forall|j: int| 0 <= j < i ==> final(wm).value >= #[trigger] targets@[j],
    decreases targets@.len() - i,
{
    wm.advance(targets[i]);
    i = i + 1;
}
```

`x@` is the logical view of a container (`Vec<T>` becomes `Seq<T>`). `decreases`
is required for loops and recursive spec/proof functions.

If the invariant turns out to be nothing but the conjunction of the called
function's postconditions, the property decomposed and did not need Verus. See
Q2 in SKILL.md.

## Bitvector and nonlinear arithmetic

Z3 does not reason about multiplication or division of variables by default.
Discharge those facts with `by (nonlinear_arith)` and state its hypotheses
explicitly:

```rust
proof! {
    assert(u * a <= 100_000_000) by (nonlinear_arith)
        requires u <= 10000, a <= 10000;
}
```

`by (bit_vector)` discharges a goal with a bit-level solver, but it **cannot mix
`nat`/`int` with machine integers**. Keep the asserted expression entirely in
`u64`/`u8`/etc., then lift separately.

Wrong, fails with "bitvector assertion not satisfied":

```rust
assert(byte == ((val as nat % 0x80) + 0x80) as u8) by (bit_vector);
```

Right:

```rust
assert(((val & 0x7F) | 0x80) == (val % 0x80) + 0x80) by (bit_vector);
assert((val >> 7) == val / 0x80) by (bit_vector);
assert(val % 0x80 < 0x80) by (bit_vector);
```

`by (bit_vector) requires <facts>` supplies hypotheses to that solver call.

## Quantifiers and triggers

A `forall` needs a trigger: a term the solver matches to instantiate it. If the
bound variable appears only inside arithmetic comparisons, inference fails with
"Could not automatically infer triggers".

The fix is to introduce a spec function purely to serve as the trigger term:

```rust
pub open spec fn servable(v: u64, p: int) -> bool { v > p }

// then, in the contract:
forall|p: int| first <= p < first + count ==> #[trigger] servable(final(wm).value, p)
```

Nested quantifiers always need this. In `forall|n| exists|m| n <= m && p(b(m))`
the outer `n` occurs only in arithmetic, so wrap the inner quantifier:

```rust
pub open spec fn holds_at_or_after<S>(p: spec_fn(S) -> bool, b: spec_fn(nat) -> S, n: nat) -> bool {
    exists|m: nat| n <= m && #[trigger] p(b(m))
}
// "infinitely often":
forall|n: nat| #[trigger] holds_at_or_after(p, b, n)
```

To use an `exists` fact, name its witness with `choose|x| ...`, using the same
expression as the `exists`.

## Temporal properties and metatheory

No function contract can say "eventually", but Verus's spec language can reason
about a **model**. The encoding that works:

- A system is `init: spec_fn(S) -> bool` and `step: spec_fn(S, S) -> bool`. A
  struct holding `spec_fn(S)` fields needs `#[verifier::reject_recursive_types(S)]`.
- A behavior is `spec_fn(nat) -> S`. "Always" is `forall|n|`; "eventually" is
  `exists|n|`; "infinitely often" and weak fairness are nested quantifiers, so
  they need the carrier spec functions above.
- Verus has **no inductive predicates**. Encode a Lean-style `Reachable` as
  "some finite path exists" (`exists|p: Seq<S>| is_path(sys, p) && p.last() == s`),
  and prove its constructors (`init`, `step` via `p.push(t)`) as lemmas.
- Induction is a recursive `proof fn` with `decreases`: the recursive call is
  the induction hypothesis.
- Quantifying over predicates works: `exists|inv: spec_fn(S) -> bool| ...`, with
  a closure `|s: S| reachable(sys, s)` as the witness.

This proves theorems about the model. Tying the Rust to it needs a separate
refinement proof, the expensive part, and the reason SKILL.md Q1 prefers
Stateright or loom unless a proof for every execution is required.

In the one port measured, the Verus was about half again the length of the
Lean. Most of the extra is the path plumbing that replaces an inductive
definition. Verus produces no proof
object, so where the deliverable is an independently re-checkable proof, keep it
in Lean (see [stateright-and-lightweight.md](stateright-and-lightweight.md)).

## Syntax traps that cost iterations

- In a postcondition, a `&mut` parameter must be disambiguated: `old(x)` for the
  pre-state, `final(x)` for the post-state. Bare `x` is rejected. For the whole
  value, write `*final(self)`.
- Parenthesize a cast before a comparison. `acc as nat < pow2(n)` parses `nat <`
  as the start of a generic argument list and fails with "expected `,`". Write
  `(acc as nat) < pow2(n)`.
- A narrowing `as` cast in executable code is flagged "value may be out of range
  of the target type". Prove the value fits; mark `#[verifier::truncate]` only
  when truncation is the intended behavior.
- `#[verifier::type_invariant]` requires every field to be private. A
  `pub struct T(pub u16)` cannot carry one, so its bounds become preconditions.
- Verus ignores derived `PartialEq`/`Eq`, so exec `==`/`!=` on a struct proves
  nothing until you add `Structural` to the derive list.
- Verus tries to verify unknown derives. serde's `Serialize`/`Deserialize`
  then fail ("internal item statements", "trait ... not declared to Verus").
  Mark the struct `#[verus_verify(external_derive)]`. A two-name list such as
  `external_derive(Serialize, Deserialize)` is not recognized.
- A type with a private field cannot be constructed in a `pub open spec fn`
  ("constructor for an opaque datatype"). Make those spec fns `closed`.
- `by (bit_vector)` rejects field access. Bind first: `let x = a.0;` then
  `assert(x | x == x) by (bit_vector);`.
- Use `=~=` for extensional sequence equality; `==` on `Seq` often will not close.
- `assert(...)` inside exec code is a proof obligation, not a runtime assert.

## When a proof will not close

Watch the error count across iterations. If adding a lemma makes the count go
**up**, each lemma is contributing its own unmet preconditions and the proof is
diverging rather than converging. Stop and reconsider the formulation.

The known-hard shape is bit manipulation inside a loop: it needs an inductive
invariant and a bitvector-to-integer bridge simultaneously. If the loop bound is
a property of the data type, that code belongs in Kani instead (SKILL.md Q3). A
LEB128 decoder is the canonical example of a proof that does not close cheaply in
Verus and is trivial in Kani.

Never close a stuck proof with `assume`, `admit` or `external_body`. Run the
final check with `cargo verus focus -- --no-cheating`, which rejects all of
those plus `assume_specification` in your crate. Use `focus`, not `verify`:
`verify` applies the flag to `vstd` too, which uses `assume` internally, so a
fresh build fails there. If it passes, nothing was waved through. If the crate
legitimately bridges to unverified code, `--no-cheating` fails on exactly those
bridges: they are the trusted surface, so list each one and justify it.
