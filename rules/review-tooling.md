# Independent review and receipts

Bind every review to a known source, base and candidate. Ask a different reviewer
or review agent to independently examine the diff, affected paths, spec and tests.

- Use one finding list for contract and scope, architecture, semantic behavior,
  safety boundaries and regression coverage. Keep design review distinct from
  code review, and avoid repeating the same code scan.
- Report blocking findings with a location, expected behavior, reproducible
  evidence, impact and a narrow fix direction. Separate release risks from
  defect findings and actionable suggestions.
- Review only the affected areas after a fix, then confirm outstanding findings
  and archive the original evidence. Recheck the final candidate before recording
  approval with `sunai review`.
- GitHub comments, local review and merge readiness have different receipts.
  A passing local review can be carried into a PR on the same commit with links.
