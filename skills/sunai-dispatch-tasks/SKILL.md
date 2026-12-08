---
name: sunai-dispatch-tasks
description: Split a frozen SunAI full design into ordered module work, ownership and measurable acceptance tasks.
---

# Dispatch Tasks

## Dispatch module work

Read the frozen cross-module design and spec. List the modules, dependency
edges and owners. For one owner, carry the assignment through. For multiple
owners, collect only the missing or conflicting assignments.

Order module work so shared contracts and prerequisites are ready for
consumers. For each unit specify its owner, dependencies, expected artifacts,
scenario IDs, design review and completion checks. Mark parallel work and
dependency blockers explicitly. Use `tasks.md` as the task list.

Keep existing task status when updating a plan. For an unresolved contract
boundary or ambiguous ownership, return to technical design. For a delta
change keep one aggregate task list and review.
