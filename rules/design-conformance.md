# Design conformance

Before code review, map each approved requirement and scenario to implementation,
tests and the expected observable result.

- Check interfaces, defaults, validation, external effects, compatibility and
  failure behavior against the frozen design. Use the actual entry points and
  commands to substantiate each claim.
- Resolve changed decisions in the design first, then verify the affected code
  and tests again. Record the agreed deviation and its impact on consumers.
- When the design specifies an exact persisted JSON shape, freeze the approved
  contract and compare it with data captured at the actual write boundary.
- For flow changes, check that diagnostic output identifies the relevant
  operation and result without exposing confidential fields.
- A green command supports the executed scope. Record any scenario or dependency
  that still needs external acceptance.
