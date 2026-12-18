# Agent skills

This repository contains reusable skills for codebase understanding, code
review, performance work, planning, and driving interactive coding-agent
sessions.

## Skills

### [`become-expert`](become-expert/SKILL.md)

```bash
npx skills install bobisme/skills@become-expert
```

Builds a deep understanding of a codebase by reviewing its documentation,
mapping its structure, and tracing important execution and data flows. Use it
when starting work in an unfamiliar project or before making substantial
changes.

### [`bevy-review`](bevy-review/SKILL.md)

```bash
npx skills install bobisme/skills@bevy-review
```

Reviews Bevy ECS code for idiomatic, maintainable, and performant design,
including systems, components, messages, observers, schedules, queries,
resources, and plugins. It includes reference material for checking Bevy 0.19
APIs and migrating older patterns.

### [`blender-procedural-materials`](blender-procedural-materials/SKILL.md)

```bash
npx skills install bobisme/skills@blender-procedural-materials
```

Dependency: Blender with its Python `bpy` API. The skill targets EEVEE Next and
creates fully procedural shader materials for terrain tiles and other game
assets without image textures.

### [`extreme-performance`](extreme-performance/SKILL.md)

```bash
npx skills install bobisme/skills@extreme-performance
```

Runs measurement-guided performance work: establish a reproducible benchmark,
profile the real bottleneck, apply high-leverage algorithm or data-layout
changes, and re-measure each meaningful optimization. It can use tools such as
`perf` and flamegraphs when they are available.

### [`fresh-eyes`](fresh-eyes/SKILL.md)

Credit to [Jeffrey Emanuel](https://github.com/Dicklesworthstone).

```bash
npx skills install bobisme/skills@fresh-eyes
```

Performs an exploratory, independent code review by tracing selected files
through their callers and dependencies, then methodically looking for bugs,
mistakes, and code smells and correcting the issues it finds.

### [`groom-bones`](groom-bones/SKILL.md)

```bash
npx skills install bobisme/skills@groom-bones
```

Dependencies: the [`bones`](https://github.com/bobisme/bones) CLI (`bn`) and a
project with its Bones state available.

Reviews and refines planned Bones for user value, sequencing, granularity,
dependencies, integration coverage, testing, and documentation. It also adds
the required phase exit gates.

### [`idea-wizard`](idea-wizard/SKILL.md)

Credit to [Jeffrey Emanuel](https://github.com/Dicklesworthstone) for the original idea.

```bash
npx skills install bobisme/skills@idea-wizard
```

Dependencies: the [`bones`](https://github.com/bobisme/bones) CLI (`bn`).

Generates and evaluates one hundred product or project ideas, distills them to
the ten strongest options, and creates detailed, groomed Bones for those
recommendations.

### [`plan-to-bones`](plan-to-bones/SKILL.md)

```bash
npx skills install bobisme/skills@plan-to-bones
```

Dependencies: the [`bones`](https://github.com/bobisme/bones) CLI (`bn`).

Transforms a plan or specification into a comprehensive, granular Bones
backlog, including goals, child tasks, dependency structure, sizes, acceptance
criteria, and implementation context.

### [`rust-build-speed`](rust-build-speed/SKILL.md)

```bash
npx skills install bobisme/skills@rust-build-speed
```

Speeds up a Rust workspace's edit-build-test loop and CI by measurement:
cargo-nextest, slow-test triage, the dev profile, lint beside test, seeded
targets for new checkouts, CI cache keys and test archives. It also lists
what did not pay off (mold, sccache, blanket opt-level) and why.

### [`rust-deterministic-simulation`](rust-deterministic-simulation/SKILL.md)

```bash
npx skills install bobisme/skills@rust-deterministic-simulation
```

Builds and operates deterministic simulation testing (DST) for Rust systems:
the real system runs against an injected clock, RNG, I/O and faults, all driven
from one seed. It covers the generator/plan/driver split, the determinism
contract, fault injection, oracles, shrinking, and seed replay for flaky or
unreproducible failures.

### [`rust-formal-verification`](rust-formal-verification/SKILL.md)

```bash
npx skills install bobisme/skills@rust-formal-verification
```

Routes a Rust correctness property to the right tool — Kani, Verus, loom,
Stateright, proptest, cargo-fuzz, or cargo-mutants — then applies it and checks
that the result is not vacuous. Reference material covers harnesses, loop
invariants and function contracts, memory-ordering and missed-wakeup bugs, and
when a verifier is worth adopting.

### [`vessel-agents`](vessel-agents/SKILL.md)

```bash
npx skills install bobisme/skills@vessel-agents
```

Dependencies: [Vessel](https://github.com/bobisme/vessel) and
[agentbus](https://github.com/bobisme/agentbus).

Runs Codex, Claude, Antigravity/Gemini (`agy`), or OpenCode as named
[`vessel`](https://github.com/bobisme/vessel) processes. It covers spawning and
sizing agent TUIs, sending prompts safely, waiting for reliable completion,
collecting results, handling approval prompts, running agents in parallel, and
cleaning them up afterward.

Use this skill when Vessel should own the guest processes or when sessions need
to remain available across multiple turns without depending on a Zellij layout.

### [`zellij-agents`](zellij-agents/SKILL.md)

```bash
npx skills install bobisme/skills@zellij-agents
```

Dependencies: [Zellij](https://zellij.dev/) and
[agentbus](https://github.com/bobisme/agentbus).

Runs Codex, Claude, or OpenCode in dedicated Zellij tabs. It covers launching
agents in a shared `agents` session, sending multiline prompts safely, detecting
turn completion through `agentbus`, following up in the same session, managing
parallel guests, and shutting them down.

Use this skill when agents should be visible and resumable in Zellij, especially
when a person may want to watch or take over a session with
`zellij attach agents`.

Each directory's `SKILL.md` contains the complete workflow, command recipes,
safety notes, and troubleshooting guidance.
