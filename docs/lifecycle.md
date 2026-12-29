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

Use `--require-characterization-approval` at start for a change whose existing
scenarios require a written approval. Run the planned project checks on the
current candidate while those scenarios are pending. Have the maintainer
check the original implementation and requirements at the base, then list
only the existing cases they approve. Get the base, candidate and
`requirements_hash` values from `sunai status`.

```json
{
  "base": "<base commit>",
  "candidate": "<current candidate hash>",
  "requirements_hash": "<current requirements hash>",
  "by": "<maintainer who approved the scope>",
  "scenarios": {
    "empty-input": "The base already returns zero for an empty list."
  }
}
```

Run the real forward test for each approved case. Archive the approval with
the forward record and keep final code review as a separate gate.

```sh
sunai characterize example empty-input --approval /tmp/approved-cases.json \
  -- python3 -m unittest tests.test_average.AverageTest.test_empty_input
```

Changes to the candidate or confirmed requirements require a current
approval and a new execution. Use normal TDD for new or changed behavior.

## Revalidate a recorded scenario

When a current candidate changes and the reviewed requirement and assertions
still apply, use `sunai scenario-plan example` to get the stale cycle's
`history_hash`. This hash includes the current requirements and decisions.
Use `sunai status example` to get the current candidate hash.
An independent reviewer compares the current assertions with the original
test and logs before supplying a private JSON review like this one.

```json
{
  "scenario": "empty-input",
  "candidate": "<current candidate hash>",
  "history_hash": "<scenario history hash>",
  "by": "<actual reviewer>",
  "implementer": "<actual implementer>",
  "note": "<evidence that the requirement and assertions still apply>",
  "requirements_unchanged": true,
  "assertions_unchanged": true,
  "decision": "pass",
  "blocking": []
}
```

Run `sunai scenario-revalidate example empty-input --report /tmp/review.json`.
SunAI verifies the original Red failure, all three logs and the command's
recorded environment, then runs that command on the current files. A
passing run adds a separate receipt and preserves the original steps.
The reviewer identity and conclusion are attestations. If the assertions
change, reset the scenario and record a new Red, Green and Refactor cycle.
Cycles without a recorded environment can still use the regular
`sunai tdd` and `sunai scenario-reset` commands.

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

### Record runtime acceptance for a reviewed build

Declare cases at `sunai start` with repeated `--require-acceptance CASE`
and select the approved environment with `--acceptance-environment staging`.
Record the tested build's fixed artifact ID and the `requirements_hash`
from the local audit for that commit. Compare each case with the
approved expected outcome and link to sanitized evidence of the observed
result. Example import format for a change that requires `empty-input`
and `read-result`.

```json
{
  "candidate": "<audited candidate hash>",
  "commit": "<full commit ID tested in staging>",
  "requirements_hash": "<hash from the commit audit>",
  "environment": "staging",
  "artifact": "test-build-42",
  "cases": {
    "empty-input": {"status": "pass", "evidence": "https://example.com/runs/42/empty-input"},
    "read-result": {"status": "blocked", "evidence": "https://example.com/runs/42/read-result"}
  }
}
```

Import the report with `sunai acceptance example --commit HEAD --report /tmp/acceptance.json`.
Then run `sunai audit example --commit HEAD --acceptance`. Cases marked
`fail` or `blocked`, missing cases, changed decisions or a changed receipt keep
acceptance pending. If cases were declared, a `--delivery` audit checks
acceptance and CI together. Local audits and pre-push hooks can run before
the reviewed build reaches the test environment. The project runner
executes the approved cases and verifies which artifact is deployed.

### Review a merge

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
