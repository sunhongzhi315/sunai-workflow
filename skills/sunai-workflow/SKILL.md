---
name: sunai-workflow
description: Plan and deliver code changes with sunai in a Git repository. Use when asked to run the sunai workflow, resume a sunai change, or prepare a sunai change for pull request review.
---

# SunAI Workflow

Run commands from the target Git worktree with the installed `sunai` CLI.

1. Inspect the repository's instructions, relevant code, existing tests, and any
   issue or design material. For read-only requests, stop after the assessment.
2. Run `sunai doctor` to inspect the worktree, then `sunai classify` with the
   estimated files, modules, owners, contract, migration, architecture, and
   release flags. Add risks for security, compatibility,
   or integration where they apply. Keep a short plan for lite changes, cover
   affected components for delta changes, and document contracts, ownership,
   rollout, and rollback as applicable for full changes. Resolve decisions
   that would change the acceptance criteria before starting implementation.
3. Put the agreed plan and acceptance scenarios in a repository file. Run
   `sunai start` with it and declare each scenario by ID. Use `sunai status`
   for an existing change. Use the target branch's merge base for `--base` if
   the worktree already contains commits for this change.
4. For each code scenario, write a targeted test, run `sunai tdd ... red` with
   a pattern for the intended assertion, implement the smallest fix, and run
   green and refactor with the same test command. Use the repository's real
   test entry points. Execute the required checks through `sunai check`.
5. Review the diff from the recorded base, including untracked files that will
   be submitted. Check acceptance, edge cases, compatibility, and scope.
   Have a separate maintainer or review agent examine the candidate. Record who reviewed the
   candidate using `sunai review` and the candidate from `sunai status`.
6. Run `sunai audit` and address each pending item. After edits, rerun stale
   checks and scenario refactor steps, and review the updated candidate. A
   change to the agreed spec starts a new run with the revised criteria. Save
   reusable findings in the relevant project documentation when applicable.
7. For an authorized GitHub handoff, verify that the staged diff matches what
   was reviewed. After committing, run `sunai audit <change> --commit HEAD`.
   Put the scope, test summary, and remaining limits in the PR.
   Keep local state and logs out of the PR and verify GitHub CI independently.
