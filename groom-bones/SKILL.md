---
name: groom-bones
description: Critically review and refine planned bones in plan space for user value, sequencing, and implementation readiness. Use after creating bones from a plan, during grooming, or before starting implementation.
---

# Analyze Planned Bones

Look over the bones in this project -- make sure they're clear, make sense, and align with the plan (if there is one).

- Make sure they're granular -- large bones should be decomposed.
- Make sure the dependencies are set up correctly.
- Make sure we have enough to cover testing and quality sufficiently.
- Make sure we there are bones to cover **integration** as well as the
  implementation of features.
- If the project leverages property testing, fuzzing, formal verification, etc,
  then make sure that's captured in bones.
- Make sure there are bones to keep the project's documentation in sync.

Go ahead and make any edits, create or combine bones as necessary.

Phases should have exit gates and have the label, "goal:manual" so they don't close automatically.

Run `bn tldr` to get a refresher on how to use bones.
