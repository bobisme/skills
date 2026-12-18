# loom

Exhaustive interleaving checker for single-process concurrent Rust. Permutes
thread schedules **and** memory orderings under the C11 model, running the real
types rather than a model of them.

## Contents

- What loom does and does not cover
- Wiring it up
- Writing a model
- Controlling the state space
- Reading a failure
- Traps

## What loom covers

- Data races and lost updates through `Arc`/`Mutex`/`RwLock`/atomics.
- Memory-ordering bugs: a `Relaxed` that needed `Acquire`/`Release`, a missing
  fence. loom explores orderings a given machine happens never to produce, which
  is why it finds bugs that survive years of running on x86.
- Missed wakeups and lost notifications in a waker or condvar protocol.
- Deadlock between locks acquired in inconsistent order.

**It does not cover** multi-process or networked behavior (that is Stateright),
value-level functional correctness (Kani or Verus), or anything about real
timing. loom has no clock; it explores orderings, not durations.

## Wiring it up

loom substitutes its own instrumented concurrency primitives, so the code under
test must import them conditionally:

```rust
#[cfg(loom)]
pub(crate) use loom::sync::{Arc, Mutex, RwLock};
#[cfg(loom)]
pub(crate) use loom::sync::atomic::{AtomicUsize, Ordering};
#[cfg(loom)]
pub(crate) use loom::thread;

#[cfg(not(loom))]
pub(crate) use std::sync::{Arc, Mutex, RwLock};
#[cfg(not(loom))]
pub(crate) use std::sync::atomic::{AtomicUsize, Ordering};
#[cfg(not(loom))]
pub(crate) use std::thread;
```

Then route every use in the module through that alias. A single direct
`std::sync::Mutex` left behind is invisible to loom and silently reduces what the
model covers.

Run with the cfg enabled:

```bash
RUSTFLAGS="--cfg loom" cargo test --test loom_model --release
```

`--release` matters: loom models are slow and the state space is large.

## Writing a model

```rust
#[test]
fn no_missed_wakeup() {
    loom::model(|| {
        let wm = Arc::new(Watermark::new(0));
        let reader = {
            let wm = wm.clone();
            loom::thread::spawn(move || wm.wait_for(1))
        };
        wm.advance(1);
        reader.join().unwrap();
        // If a wakeup can be lost, some interleaving hangs or asserts here.
    });
}
```

`loom::model` re-runs the closure once per distinct interleaving, so keep it
**small**: two threads, one or two operations each. Anything larger explodes.

Assert the invariant inside the closure. State that must survive across
iterations belongs in `loom::lazy_static!` or is rebuilt each run.

## Controlling the state space

Exhaustive exploration is factorial in operations. When a model will not finish:

- Cut to two threads and the minimum operations that can exhibit the bug.
- Bound preemptions: `LOOM_MAX_PREEMPTIONS=3` explores far fewer schedules while
  still catching most real bugs. Treat a bounded run as a strong test, not a
  proof, and say which it was.
- `LOOM_CHECKPOINT_FILE` resumes a long exploration across runs.

## Reading a failure

Set `LOOM_LOG=1` and `LOOM_LOCATION=1` for a thread-by-thread trace of the
failing schedule with source locations. loom failures are deterministic: the same
model replays the same interleaving, so a failure is directly debuggable, unlike
a flaky stress test.

## Traps

- **A missed alias.** Any `std` primitive not routed through the `cfg(loom)`
  alias is uninstrumented, and loom will not explore its orderings. When a model
  passes suspiciously fast, check the imports first.
- **Spin loops never terminate** under loom's scheduler. Use
  `loom::thread::yield_now()` inside any spin, or loom will hang rather than fail.
- **Real time does not exist.** A model that sleeps or polls a clock is
  meaningless; restructure to signal explicitly.
- **Passing is bounded evidence.** loom is exhaustive only over the schedules it
  explored, at the thread and operation count you gave it. A passing two-thread
  model says nothing about a three-thread bug.
