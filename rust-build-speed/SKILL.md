---
name: rust-build-speed
description: Make a Rust workspace's edit-build-test loop and CI fast by measurement - dev profile tuning, cargo-nextest, slow-test triage, CI caching and test archives, workspace target seeding, parallel lint and test, and what not to bother with (mold over rust-lld, sccache for workspace crates, blanket opt-level). Use when builds or tests feel slow, when `cargo test` or CI takes too long, when agents or developers wait on checks, when a new checkout or worktree builds everything from scratch, when CI cache never seems to help, when a test suite is dominated by a few slow tests, or when asked to speed up compilation, iteration, or CI for a Rust project.
---

# Rust build and test speed

Distilled from a real campaign on a ~12-crate, ~10,000-test Rust workspace
(64-core workstation, 2-vCPU GitHub runners, several agents building at once).
Every claim below was measured there; the numbers are ratios to expect, not
promises. **Measure your own before you change anything.**

## The method (do not skip)

1. **Write down the loop you are speeding up.** "Edit one line in crate X,
   then lint + test" is a loop. "CI from push to green" is another. "First
   check in a new checkout" is a third. They have different bottlenecks.
2. **Measure A/B, alternating, in separate target directories**, one build at
   a time, recording machine load (1-minute load average) with each number.
   On a shared machine a single sample is noise: alternate A, B, B, A.
3. **Split wall time into phases**: lint, build, test, doctest, setup/cache.
   `cargo build --timings`, `/usr/bin/time -v` (CPU vs wall), nextest's
   `Summary` and JUnit per-test times.
4. **Wall vs CPU.** On a big machine, wall time is bounded by the slowest unit
   or test. On a small CI runner, CPU is the budget: parallelising a test
   there buys nothing; making it cheaper does.
5. **Keep a notes file** (`notes/build-speed.md`): every number, before and
   after, and a "Tried and rejected" section with the measurement that killed
   each idea. It stops the next person retrying the same dead ends.

## Levers that worked, in order of payoff

### 1. cargo-nextest (tests 240 s -> 29 s, 8x)

`cargo test` runs binaries one after another and a binary's tests as threads
of one process. nextest runs every test as its own process, all binaries side
by side.

- The big win is often hidden **process-wide locks**: tests that share a
  fixture take a global mutex, so under `cargo test` they queue (17 tests
  "running over 60 s" were waiting on one lock; each took ~1 s alone). Under
  nextest each process has its own state; the lock is never contended. Leave
  the locks in so `cargo test` stays correct.
- nextest **does not run doctests**: add `cargo test --doc` to the check.
- Configure `.config/nextest.toml`: `slow-timeout = { period = "60s",
  terminate-after = 5 }` (a real hang guard instead of the CI job timeout),
  failure/slow output only, no fail-fast, `--retries 0` (a flake must fail,
  not hide).
- `default-filter` keeps a very slow exit-grade suite out of the everyday
  check while a separate recipe/CI job still runs it.
- `threads-required = N` for a group of CPU-heavy tests that starve each other
  on small runners.
- Make `just check` refuse to fall back to `cargo test` silently.

### 2. Fix the slow tests themselves (often the real win)

Sort tests by time (nextest JUnit) and look at each slow one **alone, under
strace or with timestamps**. In this campaign almost every slow test was
waiting, not computing:

| Cause found | Fix |
|---|---|
| Waiting for a condition that never happens, until a 30 s guard | Wait for what is actually written (33 s -> 2.7 s) |
| Product's default rate limit (10 req/s) in a lab test sending 100 requests | Configure the rate in the test's config (28 s -> 0.6 s) |
| A handshake held open until a server timeout | Half-close the client so the server answers at once (10.4 s -> 0.4 s) |
| ~100 child processes in sequence | Run them on N threads, collect, check in input order (24 s -> 3 s) |
| Expensive global (schema registry, clap tree) rebuilt per call / per case | Build once: `OnceLock`/`LazyLock`, or lazily on first use (148 s -> 0.3 s; one fix sped up ten tests) |
| 30,000 SQL inserts each parsed / committed alone | One prepared statement, one transaction |
| `fsync` on a busy disk (7,000 calls, 3.8 s -> 116 s) | An `LD_PRELOAD` no-op fsync shim for tests, with an env var to keep real fsync for fault-injection runs |
| Huge inputs in a debug build (13 x 20 MiB bodies, 5,000-case matrices) | Smaller default size asserting the same per-byte bound; full size in a nightly/soak job behind an env var, guarded by a test that the soak still sets it |
| Test found a real browser on CI's PATH and ran it (19 s) | Hermetic PATH; the test asserts more, not less |

Rules: never weaken an assertion, cut a case count drawn from a fixed seed, add
a retry, or add a sleep. A test whose time **is** the point (a real timeout
under test) stays; write down why. Timing-sensitive tests that fail when the
code gets faster are findings about the test, not reasons to keep code slow.

### 3. Dev profile (rebuild after a core-crate edit ~halved, target 38 GB -> 12 GB)

```toml
[profile.dev]
debug = "line-tables-only"        # file:line in panics/backtraces stays
[profile.dev.package."*"]
debug = false
opt-level = 2                     # dependencies optimised: tests 1.5-2x faster in CPU
[profile.dev.package.my-hot-crate]
opt-level = 1                     # only crates whose own code is a test hot loop
```

- Dependencies at opt-level 2 cost ~45 s once per cold target and nothing per
  edit (smaller dependency code even links faster). Big win on CPU-bound CI.
- opt-level 1 on *your* crates only where property tests spend their CPU;
  every edit of those crates rebuilds slower, so be selective. opt-level 1 on
  every crate doubled the cold build and exposed timing-dependent tests.
- Debug info level does not change how long tests run.

### 4. Lint beside test (an edit-check 77-105 s -> ~60 s; a first check 425 s -> 279 s)

Run `cargo clippy` with `CARGO_TARGET_DIR=target/lint` **at the same time** as
the test build in `target/`. Cargo's build lock is per target directory, so
they do not wait for each other. Print each half's log whole at the end,
failing half last; fail if either fails; Ctrl-C kills both process groups.
Costs ~0.3 GB disk (build scripts and proc-macros built twice). Keep a serial
mode for debugging.

### 5. Seed new checkouts with built dependencies (first check ~2x faster)

Worktrees/agent workspaces start with an empty `target/`. Keep a
dependencies-only seed (built from main, workspace crates' units and
fingerprints **removed**) and copy it into each new checkout's empty target.

- **Never ship your own crates' units in the seed.** Cargo decides a path
  package is fresh from file mtimes; a checkout whose files are *older* than
  the seed reuses stale units (proved with a `compile_error!` that still
  "built"). Dependencies are safe: their version is in the fingerprint.
- Incremental state from another checkout saves nothing (rustc rebuilds), and
  copying it costs more than it saves. Dependencies-only: 2 GB, 2-4 s copy.
- The seed goes stale only when `Cargo.lock`, the profiles, the toolchain,
  `vendor/` or `.cargo/` change. Stale is never wrong, only slower. Provide
  `seed-status`; refresh after such merges.
- Atomic: copy to `target.seeding` then rename; never prune a seed being
  copied (shared lock).

### 6. A check stamp (skip a re-check of an identical tree)

A passing check writes the hash of the working tree it passed on
(`git write-tree` of a temp index with everything added) to
`target/.check-ok`, only if the tree is unchanged at the end. The merge step
skips its own check when the stamp equals `HEAD^{tree}` and nothing is
uncommitted. Any later edit or untracked file invalidates it.

### 7. CI

- **Check the cache key includes the root `Cargo.toml`** (a virtual
  manifest holds `[profile]`). Swatinem/rust-cache hashed only member
  manifests; after a profile change every run restored unusable artifacts,
  rebuilt all 352 crates, and never saved (a "full match" skips the save).
  Fix: `key: ${{ hashFiles('Cargo.toml') }}`. Builds went 23 min -> 9 min.
- **Build once, test in slices from an archive**: `cargo nextest archive`
  in one job, upload, then `nextest run --archive-file --partition hash:N/M`
  in M jobs with no toolchain. Gotchas: extract to the **same absolute
  path** (`env!("CARGO_MANIFEST_DIR")`, `CARGO_BIN_EXE_*` are baked in);
  create `target/tmp` for `CARGO_TARGET_TMPDIR`; set `INSTA_WORKSPACE_ROOT`.
- **Find out the runner's real size** (print `nproc`, CPU model, memory).
  "4 vCPU" was assumed and wrong: it was 2. Emulate it locally with one core
  and its SMT sibling (`taskset -c 0,32`), not 4 cores; per-test ratios then
  match CI uniformly (2-2.7x).
- Skip the build for pushes that change only non-code files, deciding against
  the **last green run's commit**, not the pushed commits (a paths filter
  would show green over code no run passed). Cache on failure too.
- A single required "CI ok" job that needs every other job.
- A soak job on main: unit and property tests with `--stress-count 5` and
  fresh seeds. Catches one-in-three flakes with 87% per push.
- Pin every `uses:` to a commit SHA.

### 8. Split a monolithic integration-test binary that ends the build alone

`cargo build --timings`: if one test binary is the only unit compiling for the
last 30+ s of a cold build, split it into two `[[test]]` targets. Cold build
-24%, CI test wall -22%. Check test inventories match exactly before and
after.

## Tried and rejected (with why)

| Idea | Result |
|---|---|
| **mold** | Nothing to win: recent toolchains already link with rust-lld on Linux (`readelf -p .comment` on a binary says LLD). |
| **sccache** for a second checkout | 0 Rust hits of 610 (proc-macros and incremental units are not cacheable, paths differ); only C deps hit. Seed the target instead. |
| `split-debuginfo = "unpacked"` | Within noise. |
| opt-level 2 for a hand-picked set of heavy deps | +12% cold build, no faster tests; the CPU was in our crates. `"*"` was the win, not a list. |
| opt-level 1 everywhere | Cold build 2x, two timing-dependent tests broke. |
| Wider opt-level 1 for engine crates | 0.4% suite speedup; not worth the rebuild. |
| Copying incremental state into new checkouts | rustc rebuilds anyway; copy cost exceeds savings. |
| "Overlap" check (build, then clippy while tests run) | Equal to parallel after an edit, worse for a first check. |
| Raising `recursion_limit` for E0275 on incremental rebuilds | Wrong fix: box the future as `Pin<Box<dyn Future + Send>>` at the trunk of the deep `Send` proof (127 -> 101 levels). |
| A third CI test slice | One more 1.5 min setup to divide the same CPU; only worth it if setup is small. |

## Multi-agent / shared-machine specifics

- **Memory, not CPU, kills the box.** Full checks peaked ~20 GB; several at
  once thrashed swap with no OOM kill. Use a machine-wide `flock -o` on one
  lock file for full checks (`-o` so detached children do not inherit it),
  `CARGO_BUILD_JOBS` per worker, and a memory guard. Narrow
  `cargo nextest run -p crate filter` runs need no lock.
- **The queue becomes the bottleneck** once builds are fast: N workers x
  (check + feature check + a rerun after a lint slip) serialized. Attack the
  number of full checks (stamp, one shared build per feature set) before the
  compiler.
- Feature-gated code needs its own full run (`--features x`); that is a
  second full build and test. Measure which test binaries actually change with
  the feature before running them all twice. If **dependencies** rebuild
  because feature unification differs between the two builds (or per-crate
  `cargo clippy -p`), try `cargo-hakari` (a workspace-hack crate) and measure;
  unmeasured here.
- `/tmp` on tmpfs fills under many workers: put test `TMPDIR` on disk in
  `target/tmp` via a short symlink (Unix socket paths max 107 bytes).
- Tests that leak processes slow every later run: tie test children to the
  test (process group + pidfd watch) so a killed test leaves nothing.

## Checklist

- [ ] Loops named; baseline measured (wall, CPU, load) per phase
- [ ] nextest + doctests; slow-timeout; retries 0
- [ ] Top 20 slow tests looked at alone; waits fixed, none weakened
- [ ] Dev profile: line-tables debug, deps opt-level 2
- [ ] Lint in its own target dir, beside the tests
- [ ] New checkouts seeded with dependencies only
- [ ] Check stamp to skip identical re-checks
- [ ] CI cache key covers root Cargo.toml; build once, archive, slice
- [ ] Runner size printed; local emulation matches CI ratios
- [ ] Notes file with before/after and "Tried and rejected"
