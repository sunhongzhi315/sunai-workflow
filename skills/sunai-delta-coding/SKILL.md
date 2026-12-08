---
name: sunai-delta-coding
description: Prepare a cross-module design for a SunAI delta change that keeps existing public contracts and shares a single owner.
---

# Delta Coding

## Prepare an aggregate design

1. Confirm which modules and callers change and which behavior remains stable.
   Reclassify if the work adds or changes a public contract, migration, owner,
   release boundary or architecture.
2. Draft one proposal, design, spec and task list. Cover module interactions,
   the baseline and intended differences, error and retry behavior, compatibility
   and relevant testing. Put a stable scenario ID on each behavior change.
3. Group tasks by scenario and available validation. Keep the design aggregate
   while a single owner can own the work.
4. Send the complete aggregate design to
   [design review](../sunai-design-review/SKILL.md). Resolve blockers, freeze
   the spec and design, and route to scenario TDD.
