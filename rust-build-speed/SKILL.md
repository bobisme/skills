---
name: rust-build-speed
description: Make a Rust workspace's edit-build-test loop and CI fast by measurement - dev profile and opt-level measured three ways, cargo-nextest and an affected-tests recipe, slow-test triage including test harness scripts, sizing integration-test binaries, check scripts that rebuild the graph, CI caching and test archives, workspace target seeding, parallel lint and test, and what not to bother with (mold over rust-lld, sccache for workspace crates, pruning tests for speed). Use when there are many integration-test binaries, when check scripts call cargo build beside the tests, when builds or tests feel slow, when `cargo test` or CI takes too long, when agents or developers wait on checks, when a new checkout or worktree builds everything from scratch, when CI cache never seems to help, when a test suite is dominated by a few slow tests, or when asked to speed up compilation, iteration, or CI for a Rust project.
---

# Rust build and test speed

Distilled from two real campaigns: a ~12-crate, ~10,000-test Rust workspace,
and an 8-crate, ~2,200-test CLI workspace whose integration tests spawn the
built binary (and Python harnesses around it) hundreds of times. Both ran on a
64-core workstation with several agents building at once; the first also on
2-vCPU GitHub runners. Every claim below was measured there; the numbers are
ratios to expect, not promises. Where the two campaigns disagreed, both
results are given: **measure your own before you change anything.**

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
5. **Measure an edit with a real edit.** Neither `touch` nor a comment-only
   edit gives the true cost: incremental compilation reuses the code it already
   generated. Time two kinds of edit per crate: a body-only change, and one that
   changes the crate's metadata (append `#[doc(hidden)] pub fn probe() -> u32 { 1 }`),
   which makes every dependent recompile against the new metadata. In
   campaign 2 a core-crate edit measured ~11 s with `touch` and 19 s with a new
   public function. Restore the file by copying back a saved original.
6. **Front end or code generation?** If `cargo check -p X` after an edit takes
   about as long as `cargo build -p X`, the crate is front-end bound (macro
   expansion, type and borrow checking, metadata): opt-level, codegen-units
   and linker choices will not help it; compiling less per edit (splitting
   the crate) will. For a per-pass breakdown on stable:
   `RUSTC_BOOTSTRAP=1 cargo rustc -p X --lib -- -Z time-passes` (changing
   rustc's flags invalidates the incremental cache, so this is close to a full
   compile). Campaign 2's 92k-line core with ~550 each of
   `Serialize`/`Deserialize`/`JsonSchema` derives: ~29 s front end, ~17 s
   codegen and LLVM.
7. **Keep a notes file** (`notes/build-speed.md`): every number, before and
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
- **Give the edit loop a narrower recipe than the full check**, and tell
  agents to use it (in AGENTS.md; agents run the full check by default
  otherwise). `just test-affected`: list the files changed since the branch
  left main (`git diff --name-only $(git merge-base HEAD main)` plus untracked
  files), map `crates/<name>/...` to `rdeps(<name>)`, and run
  `cargo nextest run --workspace -E 'rdeps(a) | rdeps(b)'`; any change outside
  `crates/` (scripts, fixtures, docs the tests read, `Cargo.*`) runs everything.
  Trap: several `-E` flags are **unioned**, so `-E affected -E 'test(/x/)'`
  widens the run. A plain test-name filter is **intersected** with `-E`, so
  narrow with `just test-affected some_name`.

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
| A test harness (Python, driving the binary) re-hashed a 200 MB debug binary on every check: 120 sha256 passes, ~12 s of CPU | Reuse the digest while `(st_dev, st_ino, st_size, st_mtime_ns, st_ctime_ns)` is unchanged; stat **before** hashing. ctime changes on every write or chmod and cannot be set back from user space, so tampering is still caught (test that a same-size rewrite with mtime restored is caught). Found with `python -m cProfile`, not by looking at the product |
| Harness self-tests repeating each other's work: a second full dry run in another test, 16 runs of one family on the same stub path, a pass that re-ran the previous pass's runs | Run a subset that reaches every code path (one family; a diagnostics pass runs only its new run). Slowest seven tests 107 s -> 23 s, with the same 200 distinct check names |
| A producer conformance suite run twice over the same 20 cases, once more with `--round-trip` | Pass `--round-trip` to the first run (it then covers all three producers: stricter, and one run) |
| Product read helper answering for one record by indexing the whole case (`revisers(state, id)` built a map over every record), called once per projected record: quadratic | Memoize the index on the immutable snapshot, dropped with its other derived indexes when history changes (brief 118 -> 64 ms at 640 records, 3% at 160: **grow the fixture 4x to see quadratics**) |
| Per-call wait: Python `subprocess.run(timeout=...)` with output to files polls the child, sleeping up to 50 ms per check | Reap in a thread blocking on `wait()`, join with the timeout; same kill-and-raise on timeout (404 sleeps -> 10) |
| Every process start built every CLI shortcut and deep-cloned its schema per generated flag; `main` cloned the whole clap tree to parse | Share one `Arc` per schema; parse with `try_get_matches_from_mut`, build a fresh unbuilt tree only on the error path (repair hints read the unbuilt tree) |

Many tests are CLI calls, so per-process cost multiplies. Measure the binary's
floor (`--version`, median of 20) and what main does before dispatch. A
`#[global_allocator]` of mimalloc made every command of a JSON-heavy CLI 19-38%
faster in release (+12 MB RSS); measure it A/B, interleaved, before any serde
micro-fix: with it, removing per-key clones in a JSON parser measured nothing.

**Profiling under `perf_event_paranoid=2`**: `perf record -g` fails with
"Failure to open any events"; add `--user-callchains -e cycles:u`. DWARF
unwinding gives shallow stacks; build a copy with
`RUSTFLAGS="-C force-frame-pointers=yes" CARGO_TARGET_DIR=<scratch>` and use
`--call-graph fp`. For recursive leaves (BTreeMap `clone_subtree`, drop glue),
`perf report` caller views stop at the recursion: walk `perf script -F ip,sym`
stacks yourself to the first project frame. A profile's attribution is a lead,
not a result: two "hot clone" fixes it pointed at measured no gain A/B.

Rules: never weaken an assertion, cut a case count drawn from a fixed seed, add
a retry, or add a sleep. When you cut repeated work out of a harness that
reports named checks, **diff the set of distinct check names** before and
after (normalise run IDs): the set must be identical; only the count of
repeats may fall. Deleting tests is rarely where the time is: six reviewers
over ~1,000 integration tests found 4 worth deleting. The time was in
repeated work inside tests, and in checks nothing ran or that never fired (a
guard regex that stopped matching when the help text changed skipped a whole
scan silently; grep each check's invocation and make each one fail once). A test whose time **is** the point (a real timeout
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
- **Campaign 2 found the opposite**, because its CPU was elsewhere: the
  integration tests spawn the workspace's own binary hundreds of times, so
  *your* crates are the hot loop. `[profile.dev] opt-level = 1` (all crates)
  halved the five slowest tests (145 s -> 87 s) and the full suite (106 s ->
  86 s); edit rebuilds were no slower (a smaller binary links faster); the
  cold build went 73-99 s -> 102 s. Dependencies-only `opt-level = 2` gained
  13%. So measure three variants: none, dependencies only, everything. Try
  them without editing `Cargo.toml`: `CARGO_PROFILE_DEV_OPT_LEVEL=1` or
  `--config 'profile.dev.package."*".opt-level=2'`, each with its own
  `CARGO_TARGET_DIR`.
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

### 8. Size integration-test binaries: not one per file, not one giant

Every `tests/*.rs` is its own binary that links the whole dependency graph.
Read `cargo build --timings` for both failure modes:

- **Too many.** Campaign 2 had 174 binaries in one crate. Merged into one:
  cold-build CPU for the workspace's crates 1,354 s -> 416 s, `target/` 19 GB
  -> 13 GB, rebuild after a core-crate edit 19 s -> 11 s (fewer links). Cost:
  an edit to one test file went 0.6 s -> ~4 s (the whole test crate
  recompiles). Under nextest the test run is unchanged (still a process per
  test).
- **Too few.** One test binary is the only unit compiling for the last 30+ s
  of a cold build (campaign 2's merged binary took 28 s): split it into two
  `[[test]]` targets. Campaign 1: cold build -24%, CI test wall -22%.

Merging without moving files (so docs that cite test paths stay right):
`autotests = false`, one `[[test]] name = "<x>" path = "tests/main.rs"`
that declares `mod <file>;` for each file; test names become `<file>::<test>`.
Pitfalls, each hit once:

- **A root-file name clash**: if `tests/cli.rs` already exists and holds
  tests, naming the root `cli.rs` overwrites it. Use `main.rs`, and compare
  test inventories before and after.
- Add a test that **every `tests/*.rs` is declared** in `main.rs`; with
  autotests off, a new file is otherwise silently never compiled.
- `#[path = "support/x.rs"] mod x;` in many files: clippy's `duplicate_mod`
  rejects the same file loaded as several modules. Declare `mod support { pub
  mod x; ... }` once in `main.rs` and replace each with `use crate::support::x;`.
  `pub(super)` items in the support file become private to `support`: change
  them to `pub(crate)`. Unit tests inside a support file that ran once per
  including binary now run once (the inventory drops; account for it).
- **Scripts that select test executables by target name** (consumers of
  `cargo test --no-run --message-format=json`, `--test <name>` in docs and
  scripts, nextest `binary(<name>)` filters) must now select the module:
  `--test <x> <file>::`, `test(/^<file>::/)`. libtest filters are
  **substrings** (`export::` also matches `vault_export::`), so a script that
  reads results must keep only names that start with `<file>::`.
- Plain `cargo test` (often CI's fallback) now runs every file's tests as
  threads of **one process**: audit for `set_var`, `set_current_dir`, umask
  or other process state. Tests that only drive the binary as a subprocess
  are safe.

### 9. Check scripts must reuse the test build's binary

A check script (or justfile recipe) that runs `cargo build -p <cli>` or
`cargo run -p <cli>` to get the binary is a second build of the whole
graph. Built alone, the package does not get the features its siblings'
dev-dependencies turn on (`syn`'s `extra-traits`/`fold`/`visit`, `regex`,
`getrandom`), and `syn` sits under every derive. So the full check compiled
most of the graph twice: in campaign 2, about 12 s extra after a core-crate
edit, and about 50 s in a fresh checkout (one 0.5 s check took 52 s).

- **Spot it:** after a test build, run the script's build command; any
  `Compiling` line is the double build.
- **Find the cause:** diff `cargo tree -p <cli> -e normal,build -e features`
  against `cargo tree --workspace -e normal,build,dev -e features`.
- **Fix it:** have the scripts take the binary the test build already made.
  One shared helper runs
  `cargo test --locked --workspace --no-run --message-format=json` (a no-op
  once the tests are built) and picks the artifact with
  `target.name == "<bin>"`, `target.kind == ["bin"]`, `profile.test == false`.
  This is the same binary `CARGO_BIN_EXE_<bin>` names. After the fix, the
  three scripts compiled nothing after a core edit.
- This is narrower than cargo-hakari, and it was all campaign 2 needed. CI
  steps that `cargo build -p` before running binary checks have the same
  double build.

## Tried and rejected (with why)

| Idea | Result |
|---|---|
| **mold** | Nothing to win: recent toolchains already link with rust-lld on Linux (`readelf -p .comment` on a binary says LLD). |
| **sccache** for a second checkout | 0 Rust hits of 610 (proc-macros and incremental units are not cacheable, paths differ); only C deps hit. Seed the target instead. |
| `split-debuginfo = "unpacked"` | Within noise. |
| opt-level 2 for a hand-picked set of heavy deps | +12% cold build, no faster tests; the CPU was in our crates. `"*"` was the win, not a list. |
| opt-level 1 everywhere (campaign 1) | Cold build 2x, two timing-dependent tests broke. Campaign 2, whose tests spawn the workspace's binary: kept, tests ~2x faster (see section 3). |
| Dependencies-only opt-level 2 (campaign 2) | 13% faster tests; the CPU was in the workspace's own binary. |
| sccache / shared `CARGO_TARGET_DIR` across parallel agent workspaces (campaign 2) | sccache cannot cache incrementally built workspace crates, where the time is; a shared target dir serialises agents on cargo's lock and thrashes incremental state. Copy-on-write reflink copies of a warm `target/` (Btrfs, XFS) would work; ext4 and tmpfs cannot. |
| Pruning tests for speed (campaign 2) | 4 of ~1,000 integration tests were redundant; the time was in repeated work inside tests (section 2). |
| Wider opt-level 1 for engine crates | 0.4% suite speedup; not worth the rebuild. |
| Copying incremental state into new checkouts | rustc rebuilds anyway; copy cost exceeds savings. |
| "Overlap" check (build, then clippy while tests run) | Equal to parallel after an edit, worse for a first check. |
| Raising `recursion_limit` for E0275 on incremental rebuilds | Wrong fix: box the future as `Pin<Box<dyn Future + Send>>` at the trunk of the deep `Send` proof (127 -> 101 levels). |
| cargo-hakari (workspace-hack) | Halves cold per-crate/feature lint units; no change after an edit; seeding covers cold builds. See above. |
| Feature check after the default check, serially | Same work in ~1.5x the wall time of running both side by side. |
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
- Feature-gated code needs its own lint and test run (`--features x`). Run
  it **beside** the default run in one recipe, in its own target dir, not one
  after the other: an edit-check went 301 s -> 198 s wall (CPU unchanged, the
  two suites slow each other). Two reasons for the separate target dir: each
  build keeps its incremental state, and both test builds copy the binary to
  the same `target/debug/<bin>` path, so in one dir the CLI tests can run the
  wrong binary. Under the feature, run only the packages that link the gated
  code (`-E 'rdeps(the-gated-crate)'`); the rest differ only in dependency
  features and already run in the default suite. Put the feature build in the
  seed too, or a new checkout's first run builds its dependencies from scratch.
- **cargo-hakari: measured, rejected here.** It halved what a cold
  feature-clippy or per-crate `cargo clippy -p` run checked (lint-crates first
  run 935 s -> 493 s), but after an edit the wall time was unchanged (the
  slowest crate sets it), the two test builds need separate dirs anyway, and
  the seed already covers first builds. Cost: a generated crate, a line in
  every manifest, and a regenerate step for CI and every contributor. Worth
  it when per-crate builds are the everyday loop and nothing seeds targets.
- `/tmp` on tmpfs fills under many workers: put test `TMPDIR` on disk in
  `target/tmp` via a short symlink (Unix socket paths max 107 bytes).
- Tests that leak processes slow every later run: tie test children to the
  test (process group + pidfd watch) so a killed test leaves nothing.

## Checklist

- [ ] Loops named; baseline measured (wall, CPU, load) per phase
- [ ] Edits measured with real edits (body-only and public API), not `touch`
- [ ] nextest + doctests; slow-timeout; retries 0
- [ ] `test-affected` recipe for the edit loop; agents told to use it
- [ ] Top 20 slow tests looked at alone (harness scripts profiled too); waits fixed, repeated work cut, none weakened, check-name sets equal
- [ ] Dev profile: line-tables debug; opt-level measured three ways (none, deps, all)
- [ ] Integration-test binaries sized: not one per file, not one that ends the build alone
- [ ] Check scripts reuse the test build's binary (no `cargo build -p` beside the test build)
- [ ] Lint in its own target dir, beside the tests
- [ ] New checkouts seeded with dependencies only
- [ ] Check stamp to skip identical re-checks
- [ ] CI cache key covers root Cargo.toml; build once, archive, slice
- [ ] Runner size printed; local emulation matches CI ratios
- [ ] Notes file with before/after and "Tried and rejected"
