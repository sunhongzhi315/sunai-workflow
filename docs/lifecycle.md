# Lifecycle and delivery receipts

## Plan and recover a change

`sunai context implement` lists the installed references for one phase and
their hashes. Add `--show` to read their text. The selected references come
from the workflow bundle installed in the target repository.

Use `sunai decision example contract --question "Should empty input return zero?"`
to record a blocking decision, then record the agreed answer with
`sunai decision example contract --answer "Return zero."`. An open question
blocks completion and an answer change invalidates the recorded review.
Keep agreed acceptance behavior in the spec.

- `sunai scenario-plan example` shows which step is next for each declared
  scenario. It distinguishes stale evidence from a missing step.
- `sunai scenario-reset example retry --reason "Correct the fixture"` archives
  the previous state and starts that scenario again. Other scenario records
  remain available.
- If a frozen spec or design changes, approve its revision, then run the
  original `sunai start` with the updated arguments and
  `--restart-reason "Record the approved revision"`. The same change ID can
  start fresh. The original base, configured gates and outstanding decisions
  continue to apply. Use a new change ID for a different base, revised check
  policy or wider scope.
  `sunai history example` lists private archived states and their logs stay in
  the run directory.
- `sunai metrics example` counts recorded execution steps and their running
  time. `sunai render example --format html` creates a handoff from the
  current audit. Use `--commit HEAD` to include an exact commit check. Redirect
  generated reports outside the candidate if they are for private use.

## Existing behavior

Use red, green and refactor for new behavior or fixes. A maintainer can
explicitly classify an old behavior with `--scenario label --existing-scenario label`
when starting a change. Run the real forward test with `sunai characterize`
and record the maintainer decision using `--by` and `--note`. The forward
record is bound to the fixed base, current candidate and its actual command.
It supplies characterization evidence for that declared scenario. It does
not reconstruct a historical test run.

## Guard edits and verify delivery

Integrate `sunai guard-edit example src/module.py` with an agent or editor's
pre-edit step. It checks the current plan, unresolved decisions and requested
paths for the active change. For completion or push checks, use the audit or
the optional Git hooks. The integration chooses how to route its own events.

Local completion uses `sunai audit example --commit HEAD`. To keep CI receipts
for delivery, declare required job names with repeated `--require-ci` at
start. Export the run after pushing and import it on the audited commit.

```sh
# REPO is owner/name and RUN_ID is the published Actions run ID.
COMMIT=$(git rev-parse HEAD)
python3 scripts/github_ci_receipt.py "$REPO" "$RUN_ID" --commit "$COMMIT" > /tmp/sunai-ci.json
sunai delivery example --commit "$COMMIT" --report /tmp/sunai-ci.json
sunai audit example --commit "$COMMIT" --delivery
```

Run the exporter from the bundle checkout or use its path. It reads a push
run's head SHA and job outcomes using the signed-in GitHub CLI. Use a workflow
that tests the pushed checkout. Review the workflow if it selects a different
checkout. Receipt import tracks what the named source reported and runs as a
delivery check separate from the local push audit.

`sunai merge-check --source feature --target main` resolves fixed commit IDs,
lists the merge bases and uses Git's merge tree to detect conflicts. It leaves
the worktree and refs as they were. It requires Git with
`merge-tree --write-tree` and a repository with external drivers and merge
renormalization disabled. Its result is a structural preflight. Apply
required approvals and check CI for the commit that will be merged.

After integrating changes from the target branch, inspect the actual result
against both inputs. Include conflict resolutions, shared dependencies and
interactions between the two sets of changes when deciding what to retest.
Use focused project commands when you can establish the affected scope.
Expand verification when dependency, build or test infrastructure changes
make that scope uncertain. Record the applicable checks on the resulting
candidate and audit the commit that will actually be pushed. Required
pre-push and CI checks still apply.

## Trace requirements to verification

Use `python3 scripts/check_traceability.py matrix.json` with a matrix like this.

```json
{
  "requirements": ["return-zero-on-empty"],
  "scenarios": [
    {
      "id": "empty-input",
      "covers": ["return-zero-on-empty"],
      "verification": "tests/test_average.py::test_empty_input"
    }
  ]
}
```

The checker rejects unknown requirements, duplicate IDs and uncovered
requirements. The project still runs the identified tests and audits their
results. Add the checker to a frozen policy when this is a required gate.
