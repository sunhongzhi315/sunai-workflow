# SunAI Workflow

[简体中文](README.zh-CN.md) · [![CI](https://github.com/sunhongzhi315/sunai-workflow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/sunhongzhi315/sunai-workflow/actions/workflows/ci.yml)

SunAI Workflow is a Git-friendly development workflow for maintainers and coding
agents. It lets small changes use a short plan and gives larger changes room
for design, while tying test runs, checks, and review to the files being
delivered.

## 60-second demo

![Terminal demo showing a reviewed commit pass, a one-line edit block the audit, and the restored file pass again](assets/review-drift.gif)

## Try it in a temporary repository

You need [uv](https://docs.astral.sh/uv/getting-started/installation/),
Python 3.11+, and Git 2.31+ on macOS or Linux.

```sh
uvx --from https://github.com/sunhongzhi315/sunai-workflow/releases/download/v0.2.0/sunai_workflow-0.2.0-py3-none-any.whl sunai demo
```

The example creates a disposable Git repository, records a failing test for a
small Python function, fixes it, and audits the reviewed commit. It then
changes one line to show why the old evidence no longer applies and restores
the reviewed file. The final JSON contains `"complete": true`.
See the [review drift demo](examples/review-drift.md) for the walkthrough.

## Add SunAI to an existing project

Run this from your project's Git worktree.

```sh
uvx --from https://github.com/sunhongzhi315/sunai-workflow/releases/download/v0.2.0/sunai_workflow-0.2.0-py3-none-any.whl sunai init
```

SunAI installs skills in `.agents/skills/` and rules and templates in
`.sunai/`. It reports conflicts before copying files. Add the relevant
instructions from `.sunai/templates/AGENTS.md` to your project instructions.

Install the CLI once to use `sunai` in future sessions and let coding agents
run it directly.

```sh
uv tool install https://github.com/sunhongzhi315/sunai-workflow/releases/download/v0.2.0/sunai_workflow-0.2.0-py3-none-any.whl
```

If uv reports that its tool directory is outside `PATH`, run
`uv tool update-shell` and open a new shell.

## Use it in another project

1. Run `sunai doctor` to inspect Git and your worktree. Use
   `sunai classify --files 4 --modules 1` to choose the depth of your plan.
   Add `--contract`, `--migration`, `--architecture`, or `--release` when they apply.
2. Write the plan and acceptance criteria in a file in the project. From the
   worktree, run `sunai start empty-input --spec design.md --scenario empty-list`.
   Repeat `--scenario` for each behavior to test and `--artifact` for each
   additional frozen design file. Use `--kind docs` for a
   documentation change and run a documentation check through the `docs` gate.
3. Run `sunai tdd` for red, green, and refactor with the same test command.
   Red requires a failed test whose log matches the intended assertion. Pass
   the real project command after `--`.
4. Run the project's required checks with `sunai check`. For example,
   `sunai check empty-input test -- python3 -m unittest discover -v` records
   the test suite. Add required lint or build checks with `--require` at start.
5. Use `sunai status empty-input` to get the candidate hash. Review the diff
   against the recorded base and include any new files. Use `sunai review` with
   `--candidate`, `--by`, and `--note` to record who reviewed it and what they
   checked.
6. Run `sunai audit empty-input`. If the code changes, refresh the listed
   checks, rerun each scenario's refactor step against the final files, and
   review the updated diff. If the acceptance criteria change, restart the
   accepted plan with `--restart-reason` to archive the previous run.

Use `sunai --help` and `sunai <command> --help` for the full CLI reference.
See [the runnable example](examples/quickstart.sh) for the complete sequence.

### Choose the depth of the plan

| Mode | Choose it when | Plan |
| --- | --- | --- |
| Lite | One owner, one module, fewer than ten affected files | Scope and acceptance criteria |
| Delta | One owner, a wider change within existing contracts | One design covering affected modules, interfaces, and regression risks |
| Full | Multiple owners, a public contract change, a migration, an architectural change, or an independent release | Review the design and define ownership, compatibility, rollout, and rollback where applicable |

The classification uses the profile you supply. Risk checks are independent
of the mode. Add `--risk security`, `--risk compatibility`,
`--risk integration`, or `--risk isolation` at start and run a project command for
each selected gate.

### Understand the evidence

- SunAI stores state and command logs under the worktree's Git metadata
  directory. Run `sunai status` to resume a change in the same worktree.
- The candidate is the entire Git-visible working copy. It includes untracked,
  unignored files and reflects deletions and executable bits. Use an isolated
  worktree for unrelated changes. For a branch with commits already made for
  the change, pass its merge base as `--base` when starting the workflow.
- The audit checks the plan, test sequence, logs, required commands, and
  recorded review against the relevant snapshots. It exits 0 when complete,
  1 when evidence is pending, and 2 for invalid input or execution errors.
- Local records are attestations from the working copy. The audit cannot
  establish what a reviewer inspected, whether a command provided adequate
  coverage, or the state of external inputs. Ignored files, environment
  variables, symlink target contents outside the candidate, and dependencies
  installed elsewhere fall outside the fingerprint. Run commands on a stable
  worktree and use GitHub CI to check the submitted commit. Submodules need
  separate runs in their own repositories.
- Before committing, check that the staged files match the reviewed scope.
  Run `sunai audit empty-input --commit HEAD` after committing for an exact
  file and mode comparison against the reviewed working copy. A repository
  that normalizes line endings or applies Git filters can produce different
  blob bytes. Run verification in a checkout with matching bytes.
- When opening a GitHub PR, share a test summary and the links to the checks
  that ran on the PR commit. Record any finding worth reusing in the
  relevant project documentation.

The bundle includes [workflow skills](skills/), [shared rules](rules/) and
[change templates](templates/). See the [workflow guide](docs/workflow.md)
for the lite, delta and full routes and their checks.

Use [executable checks and hooks](docs/automation.md) to freeze project commands
and candidate scope, require review receipts, or guard Git operations.
Use the [lifecycle guide](docs/lifecycle.md) for run recovery, phase references,
traceability and CI delivery receipts.

## Contribute

See [CONTRIBUTING.md](CONTRIBUTING.md) for local checks and pull requests.
The project uses the [MIT license](LICENSE).
