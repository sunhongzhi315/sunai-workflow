---
name: sunai-review-suite
description: Coordinate one independent post-code review for a SunAI candidate and record the reviewed hash.
---

# Review Suite

## Review a fixed candidate

Get the candidate and base from `sunai status`. Inspect the diff and the
affected behavior outside it, including new files. Use the agreed design,
spec and task scope. Ask an independent reviewer to check the same snapshot.

Gather findings in one pass covering contract conformance, scope, dependency
boundaries, failure and security behavior, regressions and test coverage.
Distinguish new blockers from unrelated baseline issues. Include evidence and
the location for each finding.

When a change declares a storage contract, check the approved shape against
the JSON captured at the actual write boundary. Confirm the test command,
sample source and affected readers. Include the current `storage_evidence`
from `sunai status` in the review receipt.

After fixes, review the changed areas, verify the remaining findings and
confirm required commands ran on the final candidate. Record the actual
reviewer, outcome and current hash through `sunai review`. When a PR exists
carry the same receipt into [PR review](../sunai-pull-request-review/SKILL.md)
instead of repeating the whole scan.
