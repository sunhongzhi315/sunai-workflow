---
name: sunai-acceptance-testing
description: Execute authorized acceptance checks in an approved environment and capture verifiable, sanitized results.
---

# Acceptance Testing

## Run the acceptance plan

Use the agreed spec, candidate, executable cases and approved environment.
Confirm prerequisites, test identities and permitted writes or cleanup. Prefer
isolated fixtures or a reproducible test environment for effects that must
not reach shared data.

For each case record input, expected response, observable state and side
effects, actual outcome, command and evidence. Check completion for
asynchronous work. Redact credentials and private payloads before sharing.
Mark unexecuted or blocked cases with the actual dependency.

Report acceptance separately from code review and local audit. For a
reproducible project command on this worktree, use the integration or other
applicable SunAI check alongside the acceptance results.
