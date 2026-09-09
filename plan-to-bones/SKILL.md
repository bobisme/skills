---
name: plan-to-bones
description: Transform a plan document into comprehensive, granular bones with detailed documentation, dependency structure, and rich context for future understanding. Use when you have a plan or specification that needs to be broken down into actionable, well-documented work items with tasks, subtasks, and dependencies. Triggers include "turn this plan into bones", "create bones from plan", "break down plan into tasks", "convert plan to bones", or "elaborate plan and create bones".
---

# Plan to Bones

Take ALL of the plan and elaborate on it more and then create a comprehensive and granular set of bones for all this with goals, child tasks, dependency structure, and sizes overlaid, with detailed comments so that the whole thing is totally self-contained and self-documenting (including relevant background, reasoning/justification, considerations, etc.-- anything we'd want our "future self" to know about the goals and intentions and thought process and how it serves the over-arching goals of the project.)

Use only the `bn` tool (see `bn --help`) to create and modify the bones, set up hierarchy, add dependencies, and size the work.

Note that many of the bones may be already created, so avoid creating duplicates. We need the bones to be complete and comprehensive.

## Two structures: hierarchy vs. dependencies

`bn` has two distinct linking mechanisms — use both, don't conflate them:

- **Hierarchy (`--parent`)** — containment. A phase/epic is a `--kind goal` bone; the tasks that make it up are children via `--parent <goal-id>`. This is what `bn triage progress <goal-id>` and `bn bone move` operate on. Use it to mirror the plan's own section/phase structure.
- **Dependencies (`bn dep add <blocker> --blocks <blocked>`)** — sequencing. Use it only where work literally cannot start until another bone is done (a phase gating the next phase, a task needing another task's output). Two sibling children of the same goal are not automatically ordered relative to each other — wire that explicitly if the plan implies an order.

A bone can (and usually should) have both: a `--parent` for where it lives in the plan, and one or more `--blocks`/blocker deps for what must land first.

## What to Include in Bones

Make each bone self-documenting with:

- **Context & Background** - Why this work exists, what problem it solves
- **Goals** - What this accomplishes when complete
- **Reasoning/Justification** - Why this approach, what alternatives were considered
- **Implementation Approach** - How to build it, what files/components are involved
- **Acceptance Criteria** - Clear, testable completion criteria
- **Dependencies** - What must be complete before this can start
- **How This Serves Project Goals** - Connection to larger vision

Also set, per bone:

- `--kind` - `goal` for phases/epics, `task` for actionable units, `bug` for defect fixes
- `--size` - `xs | s | m | l | xl` t-shirt estimate. Granular means sized: if a bone doesn't fit comfortably as `s`/`m`, it's a goal with children, not a single task. Don't leave size unset.
- `--label` - repeatable, for cross-cutting grouping (component, workstream, etc.)

## Creating Bones

Check for existing bones first to avoid duplicates:

```bash
bn list --state open
bn search "<keyword>"
```

### Preferred: bulk-create from a YAML file

For a plan with many bones, don't shell out to `bn create` one at a time — author a YAML file and load it with `--from-file`. This is faster and less error-prone than N individual bash calls, and it's the same file/JSON/TOML-detecting loader either way.

```yaml
# bones.yaml — a bare list, or {bones: [...]}, both work
- title: "Write docs"
  kind: task
  size: m
  label: [docs]
  description: |
    # Context & Background
    ...
    # Acceptance Criteria
    - [ ] ...
- title: "Add tests"
  kind: task
  size: s
```

```bash
bn create --from-file bones.yaml --format json
```

**Important constraint**: `parent` and `blocks` fields in the YAML must be _real, already-existing bone IDs_ — there is no in-file alias/forward-reference resolution. That means hierarchy has to be built in passes:

1. **Pass 1** — create the phase/epic `goal` bones first (individually, or via a YAML file with no `parent`). Capture their IDs from the `--format json` output.
2. **Pass 2** — create the child task bones via a second YAML file, filling in `parent: <goal-id>` (and `blocks: [...]` for any known blocker IDs) using the real IDs from pass 1.
3. **Pass 3** — wire any remaining cross-goal/cross-phase dependencies with `bn dep add` (below), and reparent anything that was created flat with `bn bone move`.

For a handful of bones, individual `bn create` calls are fine too:

```bash
bn create \
  --title "Clear, actionable title" \
  --kind task \
  --size m \
  --parent <goal-id> \
  --description "$(cat <<'EOF'
# Context & Background
[Why this exists, what problem it solves, where it fits in the plan]

# Goals
[What this accomplishes when complete]

# Reasoning/Justification
[Why this approach, alternatives considered, trade-offs made]

# Implementation Approach
[How to build it, key components, files to create/modify, edge cases]

# Acceptance Criteria
- [ ] Specific, testable criterion 1
- [ ] Specific, testable criterion 2

# How This Serves Project Goals
[Connection to larger vision and objectives]
EOF
  )"
```

### Reparenting an already-flat bone

If a bone already exists but wasn't filed under its goal:

```bash
bn bone move <id> --parent <goal-id>
bn bone move <id> --parent none   # make top-level
```

## Setting Up Dependencies

After creating bones, wire true blocking dependencies:

```bash
# Pattern: bn dep add <blocker-id> --blocks <blocked-id>
# Example: bn-123 must complete before bn-456 can start
bn dep add bn-123 --blocks bn-456
```

(`bn triage dep add` is kept as a backwards-compatible alias — prefer the shorter `bn dep add` form.)

Only add true dependencies where work literally cannot proceed without completion. Don't use dependencies to express plan/containment structure — that's what `--parent` is for.

## Phase Dependencies

**When a plan has phases (Phase I, Phase II, etc.), model each phase as a `--kind goal` bone, file that phase's tasks under it with `--parent`, and wire dependencies between the phase goals so earlier phases block later ones.** Without the dependency wiring, triage treats all phases as equal priority, defeating the purpose of phased planning. Without the parent wiring, `bn triage progress` can't report phase completion.

```bash
bn create --title "Phase 1: Core" --kind goal --size xl   # → bn-aaa
bn create --title "Phase 2: Polish" --kind goal --size xl  # → bn-bbb

# Phase I goal blocks Phase II goal, Phase II blocks Phase III, etc.
bn dep add bn-aaa --blocks bn-bbb
```

Child tasks within a phase are children of their phase goal (containment), not blocked-by it (sequencing) — a task doesn't need the whole phase goal "done" to start, it needs its own actual blockers done:

```bash
bn create --title "Phase 1 task" --kind task --size m --parent bn-aaa
```

After wiring, verify with `bn triage graph` to confirm phases are properly ordered, and `bn triage progress bn-aaa` to confirm children rolled up correctly.

## Useful Commands

View existing bones:

```bash
bn list --state open
bn show <id>
bn triage graph
bn triage progress <goal-id>
bn triage plan     # parallel execution layers, sanity-checks the dep graph
```

Add tags for organization:

```bash
bn bone tag <id> <tag>
```
