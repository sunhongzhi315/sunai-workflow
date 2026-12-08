---
name: sunai-github-delivery
description: Inspect GitHub delivery state or perform the GitHub handoff of an audited SunAI candidate when authorized.
---

# GitHub Delivery

## Deliver a verified candidate

1. Confirm host, account, target repository, branch and allowed external action.
   Use the authenticated GitHub connector or `gh`. Read current branch or PR
   state before a write.
2. Check that the staged diff is in scope. After committing, run
   `sunai audit <change> --commit HEAD` and verify the pushed SHA. For an
   authorized new PR, use the project's template and draft convention.
3. Include the change, scope, scenario and test summary, review and unresolved
   acceptance limits. Keep private runtime records out of the PR.
4. Report the URL, reviewed commit, remote checks on that commit and any
   remaining user actions. Treat queued, cancelled and failed jobs distinctly.
