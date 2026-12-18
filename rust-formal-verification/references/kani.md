# Kani

Bounded model checker for Rust, built on CBMC. Automatic: no proof is written,
only a harness. Handles `unsafe`, raw pointers, and arithmetic overflow natively.

## Contents

- Invocation and output
- Complete vs approximate bounds (the central distinction)
- Writing a harness
- Known limits

## Invocation and output

```bash
cargo kani --package <crate> --harness <name>
cargo kani --harness <name> --unwind 5
```

Read the verdict from the `VERIFICATION:- SUCCESSFUL` / `FAILED` line and
`Failed Checks:`. Do **not** grep for the word "failed": every individual check
prints a `Description:` containing the text of the asserted expression, so an
assertion whose message reads "must not regress" matches a naive grep even when
it passed. Per-check lines say `Status: SUCCESS`.

`Verification Time:` is CBMC's solver time, typically a fraction of wall clock.
The rest is cargo build and codegen. Quote the solver time when comparing tools;
quoting wall clock overstates the difference by an order of magnitude.

## Complete vs approximate bounds

This is the distinction that decides whether a Kani harness means what its name
says. Both look identical in the output: `VERIFICATION:- SUCCESSFUL`.

**Complete bound.** The loop count is a property of the data type, so the bound
provably covers every execution. LEB128 of a `u64` needs at most
`ceil(64/7) = 10` groups, so `#[kani::unwind(11)]` gives CBMC one iteration of
margin to prove no eleventh is reachable. The proof is total, not partial. Say so
in the harness comment, and state the arithmetic that justifies the number.

**Approximate bound.** The loop is bounded only by an assumption you added.
`kani::assume(n <= 4)` plus `--unwind 5` verifies a strictly weaker theorem than
the one the harness name suggests. This is legitimate when the bound has a stated
engineering justification ("positions at most 2^40, about 35 years of continuous
writes"), and illegitimate when it silently stands in for "always".

**Unbounded loops cannot be done at all.** A loop over `let n: usize =
kani::any()` ranges over 2^64 iterations. Without `--unwind` the run never
terminates; with `--unwind N` you get:

```
Failed Checks: unwinding assertion loop 0
VERIFICATION:- FAILED
```

This is Kani being honest, not a bug. It refuses to claim coverage it does not
have. The only ways forward are to weaken the theorem with an assumption, or to
route the property to Verus.

## Writing a harness

```rust
#[cfg(kani)]
mod kani_proofs {
    use super::*;

    #[kani::proof]
    #[kani::unwind(11)]          // omit only when the body has no loops
    fn varint_round_trips() {
        let v: u64 = kani::any();
        let mut buf = Vec::new();
        write_varint(&mut buf, v);
        let mut p = 0usize;
        assert!(read_varint(&buf, &mut p) == Some(v));
        assert!(p == buf.len());
    }
}
```

Guidance:

- Prefer `kani::any()` over a narrowed range. Narrow only with a justification
  comment saying why the excluded inputs do not matter.
- Every harness is an **island**: it cannot cite another harness's result. That
  makes redundancy easy to introduce. Before adding one, check whether an
  existing harness already entails it (an exact-value postcondition usually
  entails the inequalities people write as separate harnesses).
- Because harnesses are islands, prefer one harness proving an exact
  postcondition over three proving weaker consequences of it.
- `kani::assume` early, to cut the state space before the code under test runs.

## Known limits

- Some std constructs are unsupported and surface as
  `unsupported_construct` checks (allocation error handlers, some `Drop` impls).
  These appear as warnings in a successful run; read them rather than ignoring
  them, since an unsupported construct on the path under test weakens the result.
- First run per machine needs `cargo kani setup`, which downloads a large bundle.
  A truncated download surfaces as `gzip: stdin: unexpected end of file`; rerun
  `cargo kani setup` to repair it.
