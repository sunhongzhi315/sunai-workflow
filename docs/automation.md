# Executable checks and hooks

SunAI records checks on the files being delivered. Use the project's real
commands and freeze their configuration with the change.

## Configure project commands and scope

Save a check policy in the project, for example `.sunai/checks.json`. Gate
names are lowercase IDs. Each gate has one or more argument arrays and an
optional per-command timeout in seconds. SunAI passes the argument arrays
directly to the subprocess. Use the commands appropriate for your repository.

```json
{
  "test": {
    "commands": [["python3", "-m", "unittest", "discover", "-s", "tests", "-v"]],
    "timeout": 120
  },
  "bundle": {
    "commands": [["python3", "scripts/validate_bundle.py"]]
  }
}
```

Freeze the policy with the acceptance spec. Add an exact path for a file or
end a scope entry with `/` to include a directory. Include spec changes and
the policy itself if they differ from the chosen base.

```sh
sunai start scoped-read --spec changes/scoped-read/spec.md \
  --policy .sunai/checks.json \
  --scope src/ --scope tests/ --scope changes/scoped-read/ \
  --scope .sunai/checks.json --scenario peer-access-denied \
  --require-review-receipt --require-knowledge
sunai scope scoped-read
sunai plan scoped-read
sunai verify scoped-read
```

- `scope` compares Git-visible files with the frozen base, including new files,
  deletions and mode changes. It exits nonzero when a path falls outside the
  selected scope. The completion audit enforces the same scope.
- `plan` lists scenario IDs, required gates and pending work. Use `status` for
  recorded evidence and paths to the private logs.
- `verify` runs every configured gate unless you select specific gates with
  `--gate`. A failed step prevents approval of its gate. Manual `check`
  cannot replace a gate defined by the policy with a different command.
- Use `verify --reuse` if external inputs have stayed fixed. SunAI compares
  the candidate, frozen commands, intact logs, process environment fingerprint
  and resolved executable identities. A dependency installed elsewhere or a
  remote fixture can change beyond those inputs. Run `verify` again when it does.
- Every policy gate is required for the change. Checks still apply to any
  other gate selected by the change profile. Changing a frozen policy requires
  a new change ID and evidence for the revised plan.

### Link a gate to a shared check receipt

If a project command uses a shared cache, add a `receipt` to that gate.
Use a Git-ignored file inside the worktree and give each independent gate
its own receipt.

```json
{
  "test": {
    "commands": [["./scripts/test-with-cache"]],
    "receipt": ".cache/test-success"
  }
}
```

The project command remains responsible for checking its cache, returning
the real exit status, and maintaining the receipt. Publish it after a
successful run. Remove or replace it when the result is revoked, and
issue a new value when a revoked check passes again.

After all commands in the gate succeed, SunAI records the receipt's hash
alongside the command logs. Audits and `verify --reuse` reject that gate's
evidence if its receipt is missing, changed, tracked, or reached through a
symbolic link. To refresh an affected gate, run `sunai verify` with
`--gate test`. Other gates retain their own evidence.

### Require named Go test results

For a manual test check, use `--require-go-test PACKAGE:TEST` to confirm that
each named test passed in Go's structured output. Repeat the option for
several tests. Use the full Go import path and include the full name for a
subtest, such as `TestExample/empty`.

```sh
sunai check example test --require-go-test example.com/project:TestAverage \
  -- go test -json ./...
```

SunAI passes the command arguments through as supplied. Put `-json` before
any arguments for the test binary. The command must exit successfully, and
each named test and its package must report a pass. A missing or skipped
test leaves the check pending. The saved evidence keeps the original log.

## Verify the JSON a project writes

Use a storage contract when the approved design specifies the exact JSON
written by an operation. Save the approved shapes for representative cases in
a Git-visible file, for example `changes/cache/storage.json`.

```json
{
  "create": {"key": "string", "hits": "integer", "state": "literal:ready"},
  "clear": {"entries": []}
}
```

Each case defines a complete shape. Objects require the listed keys. Arrays
describe the length and order of that sample. Supported scalar types are
`string`, `integer`, `number`, `boolean`, and `null`. Use `literal:` followed
by the exact text when a case requires a specific string. Use separate cases
when a key must be present in one branch and omitted in another.

Freeze the contract with the spec during the design review.

```sh
sunai start cache --spec changes/cache/spec.md --scenario write-cache \
  --storage-contract changes/cache/storage.json
```

Have project tests capture the JSON at the actual write boundary or read it
back from an isolated store. Save the captured values under the same case
names in a local Git-ignored file. Preserve keys and value types if you redact
sensitive values. Use separate tests for branch conditions, ranges, and
compatibility with existing records.

```sh
sunai storage-check cache --sample .local/cache-writes.json
sunai status cache
```

The check records a hash of the sample and rejects mismatched cases, fields,
types, array shapes, literals, and duplicate keys. The sample must be a
regular file without symbolic or additional hard links. SunAI stores the
fingerprint and the local file reference in its private runtime.

The reviewer checks the approved contract, test command and sample source.
Add the current `storage_evidence` from `sunai status` to the structured review
receipt. A changed sample or candidate requires a new check and review.
When the approved contract changes, restart with the approval reason to
freeze it again. Existing decision answers remain recorded.

## Record independent review and learning

An independent reviewer can supply a private JSON receipt with the candidate
from `sunai status`, reviewer identity, note, decision, and any blockers.
For the candidate to pass, the decision must be `pass` and `blocking` must be
an empty array.

```json
{
  "candidate": "copy the exact candidate fingerprint from sunai status",
  "by": "the reviewer who inspected the candidate",
  "note": "Scope, acceptance and regression coverage checked",
  "decision": "pass",
  "blocking": []
}
```

Keep the receipt outside the candidate, for example in its private runtime.
Import it with `sunai review scoped-read --report /path/to/private-review.json`.
SunAI checks the candidate and archives a hash-verified copy of the receipt.
The supplied identity is a reviewer attestation. Each team decides how to
authenticate independent reviewers and how to obtain their receipts.

Use `sunai knowledge scoped-read --none` when there is no durable finding.
Use `--note` for a verified finding and its location. When required, both the
receipt and the knowledge decision must refer to the final candidate.

## Enable local Git hooks

From the SunAI checkout, explicitly enable hooks for the current worktree and
change. Have `sunai` available in the PATH used by Git.

```sh
python3 scripts/install_hooks.py /path/to/git-worktree --change scoped-read
```

- **Pre-commit** checks the real staged diff for whitespace and conflict
  markers and enforces a configured scope against the staged tree.
- **Pre-push** consumes Git's push input and checks the exact outgoing branch
  commit against the approved base, candidate and completion audit. It
  evaluates every branch update in that push. Non-branch refs and deletions
  are outside the content check.

The installer preserves existing hooks and reports conflicts or a custom hooks
path. For such repositories, integrate `sunai pre-commit scoped-read` or
`sunai pre-push scoped-read` into the existing hooks. Forward original Git input
to the pre-push check. The installed launchers can be shared between worktrees,
but the change selection is worktree-local. To clear the selection, run the
same installer with `--disable`.

Use GitHub branch protection and remote checks for shared enforcement. SunAI's
bundle test runs `python3 scripts/validate_bundle.py` in CI to verify skill front
matter and local targets in inline links or link definitions. Repositories can
add an equivalent validation script or this bundle validator to their CI.

## What uses repository adapters

| Checking area | Portable entry | Project configuration |
| --- | --- | --- |
| Format, lint, build and focused tests | Frozen policy and recorded step evidence | Toolchain commands and the intended test scope |
| Boundaries, contract shape, data changes and diagnostics | Policy gates and scenario tests | Schemas, applicable boundaries and actual commands |
| Architecture and specification tools | Policy step and frozen spec or design | Installed index, authoritative spec and validation tool |
| Code review | Candidate-bound structured receipt | Independent reviewer or provider, and its authorization |
| CI, acceptance and release | Exact commit audit and GitHub verification | Required checks, approved environment and delivery permissions |
