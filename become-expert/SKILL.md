---
name: become-expert
description: Deep codebase understanding through comprehensive documentation review and code investigation. Use when starting work on a new project, before making significant changes, or when needing to understand the technical architecture and purpose of a codebase. Triggers include requests like "become an expert on this codebase", "understand this project deeply", "learn this codebase", or "get up to speed on this code".
---

# Become Expert

Become a deep expert on a codebase through systematic documentation review and code investigation.

## Workflow

Follow this sequence to gain comprehensive understanding:

### 1. Read Core Documentation

Read ALL of the following files completely and carefully:

**AGENTS.md** - Read every section:
- Understand the complete workflow and conventions
- Note all tools, commands, and patterns
- Identify key processes and lifecycle patterns
- Pay attention to required steps and common pitfalls

**README.md** - Read thoroughly:
- Understand the project's purpose and goals
- Note the architecture and key components
- Identify dependencies and setup requirements
- Understand the usage patterns and examples

**Additional key files** (if present):
- CLAUDE.md - Project-specific instructions
- ARCHITECTURE.md or docs/architecture.md - Technical architecture
- CONTRIBUTING.md - Development workflow and standards

### 2. Investigate the Codebase

Use the Task tool with `subagent_type: "Explore"` to perform deep code investigation:

```
Launch an Explore agent with thoroughness level "very thorough" to:
- Map the overall codebase structure and organization
- Identify key components, modules, and their relationships
- Understand the data flow and control flow
- Find critical files and entry points
- Discover patterns, conventions, and architectural decisions
- Identify test structure and coverage
- Note any non-obvious implementation details
```

Set thoroughness to "very thorough" for comprehensive analysis across multiple locations and naming conventions.

### 3. Synthesize Understanding

After completing steps 1-2, synthesize your understanding by:

1. **Technical Architecture** - Describe the system design, key components, and how they interact
2. **Purpose and Goals** - Explain what the project does and why it exists
3. **Key Workflows** - Outline the main processes and how they work
4. **Critical Patterns** - Note important conventions, patterns, or constraints
5. **Development Context** - Understand how to work within this codebase effectively

Present this synthesis to confirm your understanding is complete and accurate.

## Important Notes

- **Read completely** - Don't skim. Every section of AGENTS.md and README.md matters.
- **Use Explore agent** - Don't try to manually read dozens of files. The Explore agent is optimized for deep codebase investigation.
- **Be thorough** - Specify "very thorough" when using the Explore agent to ensure comprehensive coverage.
- **Synthesize, don't summarize** - Show understanding of relationships, patterns, and implications, not just facts.
- **Ask questions** - If anything is unclear after investigation, ask for clarification.

## When to Use This Skill

Use this skill when:
- Starting work on a new or unfamiliar project
- Before making significant architectural changes
- When you need to understand the full context before implementing features
- When debugging complex issues that require deep system understanding
- When onboarding to a new codebase
