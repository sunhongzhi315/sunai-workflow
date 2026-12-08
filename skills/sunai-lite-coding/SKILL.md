---
name: sunai-lite-coding
description: Prepare the plan for a SunAI lite change after classification. Use for one owner and module with a small change within existing contracts.
---

# Lite Coding

## Plan a small change

Use the change and base already established by the workflow. Verify the entry
point and applicable local rules before writing the plan. Reclassify when the
scope introduces another module, a public contract, a migration or a new owner.

Write one short plan with the goal, behavior change, preserved inputs and
outputs, failure behavior, scenario IDs and acceptance commands. A single
spec file is enough when it carries this information. Use separate design or
task files only when they improve handoff.

Resolve material acceptance questions together. Then hand off to scenario TDD
with the agreed spec. Apply all relevant risk gates and independent code
review before proposing completion.
