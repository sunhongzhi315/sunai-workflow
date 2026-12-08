# Contributing

Open an issue for a reproducible bug or for a proposed change to the CLI or
workflow. Include the expected result, what happened, and the commands needed
to reproduce it. Use a small example repository when the issue depends on Git
state.

## Run the checks

From the repository root, use a Python 3.11+ environment.

```sh
python3 -m pip install --no-deps -e .
python3 -m unittest discover -s tests -v
sh examples/quickstart.sh
```

For workflow behavior changes, test the public CLI in a temporary Git
repository. Cover the affected failure path as well as the successful path.
Update the usage examples when a command or its output changes.

## Open a pull request

Use the PR template to describe the expected behavior, test results, and
compatibility impact. Keep the diff focused. GitHub Actions runs the tests and
the example on Linux and macOS with Python 3.11 and 3.13.
