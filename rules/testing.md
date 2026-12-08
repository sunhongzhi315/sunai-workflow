# Scenario testing and verification

For new behavior and fixes, write a test per scenario and observe the intended
failure before implementing. Make it pass, then run it after refactoring.
Record the real command and its outcome through `sunai tdd` or `sunai check`.

- An already-passing characterization test records current behavior. A skipped,
  interrupted, timed-out or unrelated failing command supplies no success evidence.
- For focused verification, name the changed entry points, affected callers
  and commands. For architecture, dependencies, build or wide changes, use
  the project's full applicable test, lint and build commands.
- Use predictable synchronization for race and retry tests. Assert results for
  all participants and final state. A stubbed dependency supports only the
  parts of the behavior it exercises.
- Map each risk to a concrete check. Use compatibility checks for contract
  changes, integration checks for service boundaries and isolation checks for
  scoped data or permissions.
- Run the scenario's final step and applicable checks on the delivered files.
  Keep evidence for runtime dependencies or fixtures that the file hash omits.
