---
name: sunai-workflow
description: Route requirement analysis, implementation, review, or resumed development through SunAI in a Git repository. Use as the entry for lite, delta, and full changes.
---

# SunAI Workflow

Use the target worktree and its instructions. Shared rules and starters live in
`.sunai/rules/` and `.sunai/templates/` after bundle installation. In the bundle
repository they are under `rules/` and `templates/`. Use `sunai context` to
load the references for the current phase.

1. Determine whether the user wants an assessment or an implementation. Inspect
   the request, agreed decisions, existing change, worktree, and scoped source
   evidence with [source analysis](../sunai-source-analysis/SKILL.md). Use
   `sunai doctor` for a read-only preflight. Keep a read-only request at assessment.
2. Use `sunai classify` with the real change size, modules, owners and contract
   risks. Review unanswered acceptance questions with
   [requirements review](../sunai-requirements-review/SKILL.md). Record agreed
   answers when the run has blocking decisions.

| Mode | Route before implementation |
| --- | --- |
| Lite | [Lite plan](../sunai-lite-coding/SKILL.md) with a plan and acceptance scenarios |
| Delta | [Delta design](../sunai-delta-coding/SKILL.md) with one cross-module design and design review |
| Full | [Technical design](../sunai-technical-design/SKILL.md), [task dispatch](../sunai-dispatch-tasks/SKILL.md), [module design](../sunai-module-design/SKILL.md), and [design review](../sunai-design-review/SKILL.md) |

3. Use [spec workflow](../sunai-spec-workflow/SKILL.md) for change artifacts and
   resuming spec work. Record the stable acceptance spec with `sunai start --spec`
   and pass reviewed proposal, design or module plans with repeated `--artifact`.
   Reuse an existing run using `sunai status`. Pass a fixed review base if the
   branch already contains commits for the change. Use `--scope` to record the
   agreed file boundaries and `--policy` to freeze any configured project checks.
   If the user approves a revision to the plan, restart the same change with
   `--restart-reason` to archive the earlier evidence.
4. Apply [scenario TDD](../sunai-tdd-implement/SKILL.md), with the project's
   focused or full checks and applicable risk gates. Run the frozen check
   policy with `sunai verify`, or record project commands with `sunai check`. Add
   [acceptance review](../sunai-acceptance-review/SKILL.md) or
   [acceptance testing](../sunai-acceptance-testing/SKILL.md) when requested.
5. Check design conformance, run [independent code review](../sunai-review-suite/SKILL.md),
   and do [knowledge capture](../sunai-knowledge-capture/SKILL.md). If the change
   requires a review receipt or knowledge decision, record it for the final
   candidate with `sunai review --report` or `sunai knowledge`. Use
   `sunai audit` and close the remaining items against the final candidate.
6. Use [GitHub delivery](../sunai-github-delivery/SKILL.md) or
   [PR review](../sunai-pull-request-review/SKILL.md) for authorized external
   work. Use [merge review](../sunai-merge-review/SKILL.md) when asked for merge
   readiness. Local audit and remote verification have separate evidence.
   Use a fixed-commit CI receipt where delivery requires published checks.
