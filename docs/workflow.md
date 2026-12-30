# Workflow bundle

Install the CLI using the README and install the bundle into the Git worktree
where you develop. Run this from the SunAI Workflow checkout.

```sh
python3 scripts/install_workflow.py /path/to/your/git-worktree
```

The installer copies skills to `.agents/skills/` and shared rules and starters
to `.sunai/`. Adapt the installed `.sunai/templates/AGENTS.md` to the project's
existing instructions. Open a new coding session in that worktree and use
`sunai-workflow` for requirement or development requests. To update the bundle,
reconcile any changed local files that the installer reports, then run it again.
Use the [reviewer](../templates/roles/reviewer.md) and
[verification triage](../templates/roles/verification-triage.md) templates for
separate review and failure investigation assignments.

## Stage guide

| Stage | Skills | Evidence or output |
| --- | --- | --- |
| Discover and clarify | [Source analysis](../skills/sunai-source-analysis/SKILL.md), [requirements review](../skills/sunai-requirements-review/SKILL.md) | Fixed scope, code evidence, accepted criteria and unresolved decisions |
| Lite design | [Lite coding](../skills/sunai-lite-coding/SKILL.md) | One short plan and acceptance spec |
| Delta design | [Delta coding](../skills/sunai-delta-coding/SKILL.md), [design review](../skills/sunai-design-review/SKILL.md) | Aggregate proposal, design, specs and tasks |
| Full design | [Technical design](../skills/sunai-technical-design/SKILL.md), [task dispatch](../skills/sunai-dispatch-tasks/SKILL.md), [module design](../skills/sunai-module-design/SKILL.md), [design review](../skills/sunai-design-review/SKILL.md) | Frozen contracts, ordered work, reviewed module designs and scenario mapping |
| Spec lifecycle | [Spec workflow](../skills/sunai-spec-workflow/SKILL.md) | Explore, propose, continue, implement, validate, sync or archive |
| Implement | [Scenario TDD](../skills/sunai-tdd-implement/SKILL.md) | Actual red, green and refactor evidence and required project checks |
| Acceptance | [Acceptance review](../skills/sunai-acceptance-review/SKILL.md), [acceptance testing](../skills/sunai-acceptance-testing/SKILL.md) | Static scenario coverage or executed acceptance receipts |
| Review and close | [Review suite](../skills/sunai-review-suite/SKILL.md), [knowledge capture](../skills/sunai-knowledge-capture/SKILL.md) | Design conformance, independent candidate review and completion audit |
| Deliver when requested | [GitHub delivery](../skills/sunai-github-delivery/SKILL.md), [PR review](../skills/sunai-pull-request-review/SKILL.md), [merge review](../skills/sunai-merge-review/SKILL.md) | Verified GitHub commit, PR findings or a fixed-ref merge verdict |

Read the [workflow rules](../rules/core.md) first. Apply the rules for
[implementation](../rules/coding.md), [tests](../rules/testing.md),
[security](../rules/security.md), [design conformance](../rules/design-conformance.md),
[review](../rules/review-tooling.md), [Git](../rules/git.md) and
[project conventions](../rules/project-standards.md) as those topics arise.

## Find relevant files with an existing index

If you already have a local source index, use it to narrow file discovery.
Run this command in the target worktree to find cache settings.

```sh
sunai lookup --index .sunai/local-index.json --kind config cache size
```

Use the category that fits the question. `source` matches common code file
extensions, `config` matches settings files such as TOML and YAML, `schema`
matches SQL and DDL, and `docs` matches common text documentation extensions.
Pass short search terms as separate arguments, with phrases quoted when needed.

Supply an existing JSON export or convert it to this shape. Each node has a
repository-relative `filePath` and can include a `name`, `summary`, or string
`tags`. If the index includes `project.repositoryRoot`, its value must match
the absolute Git worktree root.

```json
{
  "nodes": [
    {
      "filePath": "config/cache.toml",
      "name": "Cache settings",
      "tags": ["size", "expiration"]
    }
  ]
}
```

The read-only command returns up to five Git-visible files in the current
worktree, ranked by the number of distinct terms that match case-insensitively.
Its JSON response contains a status and the candidate paths. A missing,
unusable, or unmatched index returns `{"status": "fallback", "paths": []}`.
Use a scoped text search when you get a fallback. Read current files to
confirm candidate matches, and use structural tools for caller or impact
questions. Follow the [source analysis skill](../skills/sunai-source-analysis/SKILL.md)
for mixed questions.

## Freeze a design and record evidence

Use the [document starters](../templates/change/) to prepare artifacts in the
target repository. Choose the plan depth with `sunai classify`. Store the
agreed acceptance behavior in the spec. For a delta or full change, pass the
reviewed proposal, design or module plans as additional frozen artifacts.

```sh
sunai classify --files 8 --modules 2 --risk isolation
sunai start scoped-read --files 8 --modules 2 --risk isolation \
  --spec changes/scoped-read/spec.md \
  --artifact changes/scoped-read/proposal.md \
  --artifact changes/scoped-read/design.md \
  --scenario peer-access-denied
```

The example assumes those files have been drafted and reviewed. Update the task
checklist as work progresses. If an approved spec or frozen design changes,
approve the revision and start it again with `--restart-reason` to archive
the previous run. `sunai status` shows the recorded checks, scenario
progress and stale evidence. Complete the applicable tests and independent
review, then use `sunai audit`. For delivery, check the committed contents
with `sunai audit scoped-read --commit HEAD`.

The CLI records spec and artifact hashes, commands and their logs, review,
and the final candidate. The skills guide decisions and human or agent review.
A team supplies its own commands, optional source index, spec tool, test
environment and GitHub permissions.

See [executable checks and hooks](automation.md) to freeze a check policy,
restrict the candidate, import a review receipt or audit outgoing Git branches.
See [lifecycle and delivery receipts](lifecycle.md) for recovery, context,
decisions, traceability and fixed-commit merge checks.
