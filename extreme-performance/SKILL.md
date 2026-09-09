---
name: extreme-performance
description: Data-driven performance optimization for making software as fast as mechanically possible. Use when a user wants extreme speedups, deep profiling, latency reduction, throughput gains, cache-aware rewrites, data-oriented design, state-of-the-art algorithms or data structures, SQL tuning, memory-layout improvements, architecture-specific optimization, or to make something insanely fast / squeeze every last cycle out of it with measurement-guided work rather than guesswork.
---

# Extreme Performance

Pursue maximum speed within the bounds of correctness. Every change needs a metric, a hypothesis, and a verification step.

## Operating Rules

- Define the target first: latency, throughput, memory, tail latency, startup, CPU, I/O, or query time.
- Establish a reproducible baseline before changing code.
- Profile before optimizing; do not guess.
- Attack the largest bottleneck first.
- If the hotspot is material, use web research to find state-of-the-art algorithms, data structures, architecture-specific techniques, database strategies, and best-known implementations before committing to a major rewrite.
- Re-measure after every meaningful change and keep only wins.
- Protect correctness; a faster wrong answer is a regression.
- Treat maintainability as a constraint to manage, not a reason to leave major performance on the table.

## Workflow

### 1. Lock the benchmark

- Prefer language-native benchmark harnesses for stable microbenchmarks and regression tracking, then validate hot paths with system profilers like `perf`.
- Use realistic workloads and production-shaped data.
- Record machine details, input size, compiler flags, concurrency, and variance.
- Prefer repeatable benchmarks over anecdotal timings.

### 2. Profile and form hypotheses

- Use `perf stat`, `perf record`, and flamegraphs for CPU-bound paths.
- Check cycles, instructions, IPC, cache misses, branch misses, page faults, allocations, syscalls, and lock contention.
- For concurrency-heavy systems, inspect scheduler behavior, wakeups, run queues, NUMA locality, cross-core traffic, and false sharing.
- For databases, use `EXPLAIN` / `EXPLAIN ANALYZE`, index stats, row counts, scan types, and query frequency.
- Use web research to check papers, vendor docs, library internals, benchmark writeups, and production reports; prefer evidence-backed techniques over folklore.
- Write explicit hypotheses like: "This hot loop is memory-bound because LLC misses dominate; a structure-of-arrays layout should improve locality."

### 3. Apply highest-leverage optimizations

- Algorithm first: reduce asymptotic cost, repeated work, and unnecessary passes.
- If the hotspot dominates end-to-end time, actively look beyond the local codebase for better DSA, research papers, engine-specific tricks, and best-known implementations.
- Data layout next: improve locality, cache-line use, prefetch friendliness, and memory density; prefer data-oriented design over pointer-heavy object graphs.
- Reduce allocations, copies, indirection, branches, locks, and syscalls.
- Batch work, exploit parallelism carefully, and avoid false sharing.
- Use SIMD/vectorization and compiler-friendly code when it materially helps.
- Consider specialized allocators, arenas, object pools, huge pages, NUMA-aware placement, lock-free or wait-free structures, and architecture-tuned kernels when measurements support them.
- For SQL: fix query shape, indexes, join order, predicates, cardinality mistakes, over-fetching, N+1s, and sort/hash spill risks.

### 4. Verify the win

- Re-run the benchmark and profiler.
- Report absolute and percent changes for the target metric.
- Check secondary effects: memory growth, worse tail latency, more contention, larger binaries, reduced readability, or portability risks.
- Keep a short note tying result back to the hypothesis.

## Preferred Thinking

- Favor big wins over clever tweaks.
- Think in cache lines, working set size, access patterns, and contention domains.
- Prefer the fastest design the measurements justify, even if it is more specialized or complex.
- Be willing to replace generic abstractions with domain-specific hot paths, precomputation, code generation, or hardware-conscious implementations.
- If a rewrite is justified, explain why the measured bottleneck warrants it.
- Push until the bottleneck moves; then profile again and keep going.
- Stop only when the target is met or the next gains are not worth the cost.

## Output Expectations

When using this skill, produce:

- baseline metrics
- bottleneck evidence
- research findings and candidate approaches
- ranked optimization hypotheses
- implemented or proposed changes
- post-change metrics
- remaining bottlenecks and next experiments
