# Implementation scope and contracts

Implement the agreed behavior through its normal entry points. Reuse existing
responsibilities, validation and tests where they preserve behavior. Keep
unrelated cleanup outside the change.

- Compare inputs, outputs, defaults, failure responses and side effects with
  the reviewed baseline. When a rule says to match existing behavior, check the
  final observable result for every affected caller.
- For changes in shared code, check incoming callers, outgoing effects and
  other entry points using the same contract. A shared helper's name alone
  does not prove behavior.
- Resolve identity and authorization at trusted boundaries. Cover peer-account
  access, concurrency, retries, idempotency and failure recovery when applicable.
- Keep wire names, storage formats and error behavior stable unless the design
  approves a change. Follow the repository's naming and formatting commands.
- When externally visible behavior changes, update the relevant spec, user
  documentation, examples and diagnostic evidence.
