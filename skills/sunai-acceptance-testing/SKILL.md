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

Before requesting approval, verify the running build and environment against
the reviewed commit. Keep the reviewed expected outcomes as the comparison
baseline. Run each authorized case once and reuse recorded observations
when presenting them for approval. Use `sunai acceptance` for declared
runtime cases and `sunai audit --acceptance --commit` to check their results.

Report acceptance separately from code review and local audit. For a
reproducible project command on this worktree, use the integration or other
applicable SunAI check alongside the acceptance results.
