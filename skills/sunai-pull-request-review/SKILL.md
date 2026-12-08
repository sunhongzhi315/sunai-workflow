---
name: sunai-pull-request-review
description: Review a GitHub pull request at a fixed head, or resolve existing review comments for a SunAI change.
---

# Pull Request Review

## Review or resolve PR feedback

Resolve the repository, PR, base and head. For read-only review, inspect the
diff and hosting checks and return findings with line locations. Use a scoped
local review receipt when it covers the same commit and review scope.

For comment resolution, read unresolved threads and related code. Classify
each as an actionable defect, question or suggestion. Fix actionable issues
within the authorized scope and rerun the focused tests and review. Explain
decisions and unresolved questions with evidence.

Publish or resolve GitHub threads only when authorized. Before any write,
recheck the current PR head and anchor inline comments to valid diff lines.
Include a verified SHA and check receipts with the handoff.
