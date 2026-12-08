# Git and GitHub handoff

Identify the target ref and reviewed scope before staging. Use an isolated
worktree when unrelated edits would enter the candidate. Preserve the user's
changes and repository branch policy.

- Stage explicit files and inspect the staged diff. Run the local audit before
  delivery and verify the resulting commit with `sunai audit <change> --commit HEAD`.
- Use the worktree hooks when the project has enabled them. The pre-commit
  hook checks staged scope and diff errors, and the pre-push hook checks
  completion against the outgoing branch commits.
- Commit, push, open or update a PR, post comments and merge only when covered
  by the user's instruction. Capture the remote commit or PR receipt.
- Verify required CI against the submitted SHA. A pending or cancelled job is
  distinct from a failed test.
- For merge readiness, compare fixed source and target commits, inspect
  conflicts and target drift, and finish with a separate merge verdict.
