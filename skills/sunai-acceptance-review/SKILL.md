---
name: sunai-acceptance-review
description: Cross-check an acceptance plan and implementation read-only before runtime verification or external QA handoff.
---

# Acceptance Review

## Trace the plan

Fix the acceptance plan, source or candidate SHA and expected behavior. For
each case, trace setup, caller entry, authorization, inputs, outputs, state
changes and asynchronous work as applicable.

Classify each case as evidenced in code, unclear, missing, or needing a
runtime check. Mark where an existing test covers it and where a fixture
replaces a real dependency. Distinguish static evidence from a live result.

Return the case ID, expected result, evidence, gap and next verification.
Escalate a disagreement with the agreed contract to requirements or design
before running the conflicting case.
