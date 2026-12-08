# SunAI Workflow development

Use [SunAI Workflow](skills/sunai-workflow/SKILL.md) to route change work.
Start with [the workflow rules](rules/core.md) and load the other rules when
their scope applies. Keep examples and fixtures generic.

Run the CLI tests and quickstart with Python 3.11+.

```sh
python3 -m pip install --no-deps -e .
python3 scripts/validate_bundle.py
python3 -m unittest discover -s tests -v
sh examples/quickstart.sh
```

Use the closest rules when testing a change in this repository. Keep delivery
actions within the user's authorization.
