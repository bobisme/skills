# Oracles and faults

What to break, and how to decide the system handled it correctly.

## Contents

- Fault vocabulary
- Placing faults
- Oracle vocabulary
- Oracle results that are useful to debug
- Validating oracles with planted defects

## Fault vocabulary

Prefer a **named, closed enum of fault sites** over scattered probability checks.

```rust
pub enum FaultSpec {
    None,
    Failpoint { name: String, phase: String },
}
```

A named site is greppable, reviewable, coverable, and stable across releases, so
a recorded seed keeps meaning the same thing next quarter. `if
rng.gen_bool(0.01) { panic!() }` has none of those properties.

Keep **selection** (the generator names a site) separate from **implementation**
(the driver arms it). That separation is what lets one plan drive both an
in-process model and the real binary: the in-proc driver flips a boolean, the
faithful driver sets an env var or sends a signal, and the plan is unchanged.

Fault classes worth having in the vocabulary:

- **Crash** — process dies at a named point. The most valuable class by a wide margin.
- **Partial write / torn write** — only the first N bytes land.
- **Lost write** — the write returns success but the data is not durable (no fsync, or a lying disk).
- **Delay** — an operation takes far longer than expected, without failing.
- **Reorder** — two independent operations complete out of issue order.
- **Duplicate** — a message or operation is delivered twice.
- **Drop** — a message or ack is never delivered.
- **Corrupt** — bytes flip; checksums should catch it, so verify they do.
- **Disk full / ENOSPC**, **EMFILE**, and other resource exhaustion at awkward moments.
- **Clock jump** — time goes backwards, or leaps forward.

## Placing faults

**Enumerate sites by phase**, and make sure the generator can place a fault at
every boundary of the operation under test. Maintain the list as data:

```rust
pub const CRASHABLE_BY_PHASE: &[(&str, &[&str])] = &[
    ("prepare", &["FP_PREPARE_AFTER_LOCK", "FP_PREPARE_BEFORE_WRITE"]),
    ("commit",  &["FP_COMMIT_BETWEEN_CAS_OPS", "FP_COMMIT_AFTER_WRITE_BEFORE_FSYNC"]),
    ("publish", &["FP_PUBLISH_BEFORE_ACK"]),
];
```

The bugs live *between* steps: after the CAS but before the write, after the
write but before the fsync, after the fsync but before the ack. A fault
vocabulary that only kills the process between whole operations will find very
little.

**Assert coverage.** A campaign of N seeds should reach every named site; write
a test that fails when one is never exercised. An unreached site is dead code
wearing an assurance costume.

## Oracle vocabulary

Prefer structural properties that hold for every system of this shape over
hand-written expected values. Expected values rot; structural properties compose
and survive refactors.

| Property | Question | Typical violation |
|---|---|---|
| **Conservation** | Is the total preserved across the operation? | Money created or destroyed; events lost or duplicated. |
| **Convergence** | Do replicas that saw the same events agree? | Permanent divergence after a partition heals. |
| **Commutativity** | Does order of independent operations matter? | Result depends on delivery order that should be irrelevant. |
| **Idempotence** | Does replaying a delivered operation change anything? | Retry double-applies. |
| **Causality** | Is any effect observed before its cause? | An effect visible before the event that caused it. |
| **Reachability** | Is committed data still reachable? | Orphaned or pruned content that was acknowledged. |
| **Monotonicity** | Does a value that must not regress, regress? | A watermark or version going backwards after recovery. |
| **Durability** | Does acknowledged data survive a crash? | Ack before fsync. |

**Run the oracle after every step**, not at the end. A violation caught at step 7
of 500 names the operation that broke it; the same violation at the end is an
archaeology project.

## Oracle results that are useful to debug

Return structured verdicts, not booleans. A bare `false` costs an hour.

```rust
pub struct OracleResult {
    pub violation: Option<InvariantViolation>,
    pub step_index: usize,
    pub observed: String,
    pub expected: String,
}

pub enum InvariantViolation {
    ReachabilityLost { object: String },
    DanglingRef { name: String },
    Divergence { left: String, right: String },
    Regression { field: String, from: u64, to: u64 },
    // ...
}
```

Name the violation *class* as an enum variant. Variants let you assert that a
planted defect trips a *specific* oracle, and let a campaign report which classes
fired rather than only how many runs failed.

## Validating oracles with planted defects

**The only question that matters about a simulator: would it notice?**

Plant a known defect and assert a specific oracle fires with a specific
violation. Keep each as a permanent test.

```rust
/// After the plan's last step, delete every owned ref for `ws` without
/// pinning a recovery ref, then prune the dangling commit so the authored
/// content is genuinely unreachable. Oracle A must fire with
/// `ReachabilityLost` on the next check.
PlantedDefect::WorkLoss { ws: String },
```

Guidance:

- **One planted defect per oracle, minimum.** An oracle with no planted defect
  has never been shown to fire.
- **Assert the specific variant**, not merely that something failed. An oracle
  firing for the wrong reason is a false sense of coverage.
- **Fire plants at a controlled point** — typically after the final step — so the
  shrinker can still minimize the prefix.
- **Plant defects the oracle should *not* catch too**, where a neighbouring
  oracle owns that class. This keeps responsibilities honest and stops one
  over-broad oracle from masking the absence of the others.

Planted defects are to a simulator what mutation testing is to a test suite, and
what breaking the code is to a proof: the step that converts "it passed" into
evidence.
