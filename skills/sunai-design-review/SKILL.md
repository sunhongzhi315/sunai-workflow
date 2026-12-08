---
name: sunai-design-review
description: Independently review an aggregate or module design before a SunAI change is implemented.
---

# Design Review

## Review the design

Use the agreed requirements, draft design, proposed scenarios, task list,
target rules and relevant source evidence. For full changes, compare module
details with the frozen cross-module contract. For delta changes, use the
aggregate design.

Check requirement coverage, module boundaries, data and authorization
decisions, validation, error paths, retries, compatibility, rollout and
testability. Confirm that a scenario can distinguish the intended result from
the previous behavior.

Return one review with the design revision, findings, blockers, recommended
fixes and any uncovered scope. Resolve blockers in the owning design. Carry
the accepted revision into the implementation stage.
