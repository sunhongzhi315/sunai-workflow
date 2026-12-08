---
name: sunai-module-design
description: Detail one module of a SunAI full change under its frozen cross-module design and agreed task assignment.
---

# Module Design

## Detail a module

Read the frozen cross-module design, task entry, relevant specs, code evidence
and module rules. Identify the exact entry points, responsibilities,
interactions, data rules and failure behavior in scope.

Write a module design covering affected interfaces, sequence, persistence,
dependencies and rollout details where applicable. Map each requirement to
scenario IDs and runnable verification. For races and retries, describe the
controlled interleavings and final observable outcomes.

Check the proposal against the upstream design. Raise contract conflicts
before implementation. Send the module design and its spec to design review,
then route the accepted scope to scenario TDD.
