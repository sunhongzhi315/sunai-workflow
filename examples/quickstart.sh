#!/bin/sh
set -eu

run_sunai() {
    if [ -n "${SUNAI_DEMO_PYTHON:-}" ]; then
        "$SUNAI_DEMO_PYTHON" -m sunai "$@"
    else
        sunai "$@"
    fi
}

python=${SUNAI_DEMO_PYTHON:-python3}
example_dir=$(mktemp -d)
trap 'rm -rf "$example_dir"' EXIT
cd "$example_dir"
git init --template= -q
git config --local user.name "sunai example"
git config --local user.email "example@example.com"
git config --local commit.gpgsign false
git config --local core.hooksPath .git/no-hooks
git config --local core.autocrlf false
git config --local core.attributesFile /dev/null
printf '__pycache__/\n' > .gitignore
printf 'def average(values):\n    return sum(values) / len(values)\n' > example.py
git add .gitignore example.py
git commit -qm "Set up an example project"

cat > design.md <<'PLAN'
# Handle empty input

Return zero for an empty list. Preserve the result for nonempty input.
PLAN

run_sunai start empty-input --spec design.md --scenario empty-list
cat > test_example.py <<'TEST'
import unittest

from example import average


class AverageTest(unittest.TestCase):
    def test_empty_list(self):
        try:
            actual = average([])
        except ZeroDivisionError:
            self.fail("empty list raised instead of returning zero")
        self.assertEqual(actual, 0)

    def test_nonempty_list(self):
        self.assertEqual(average([2, 4]), 3)
TEST

run_sunai tdd empty-input empty-list red --expect 'AssertionError: empty list raised' -- "$python" -m unittest -v test_example
printf 'def average(values):\n    if not values:\n        return 0\n    return sum(values) / len(values)\n' > example.py
run_sunai tdd empty-input empty-list green -- "$python" -m unittest -v test_example
printf 'def average(values):\n    return sum(values) / len(values) if values else 0\n' > example.py
run_sunai tdd empty-input empty-list refactor -- "$python" -m unittest -v test_example
run_sunai check empty-input test -- "$python" -m unittest discover -v
candidate=$(run_sunai status empty-input | "$python" -c 'import json, sys; print(json.load(sys.stdin)["candidate"])')
run_sunai review empty-input --candidate "$candidate" --by example-reviewer \
  --note "Example review of empty and nonempty inputs and the scoped diff."
git add design.md example.py test_example.py
git commit -qm "Handle empty input"
run_sunai audit empty-input --commit HEAD >/dev/null
printf '%s\n' 'Reviewed commit: audit passed.' >&2

printf 'def average(values):\n    return sum(values) / len(values) if values else 1\n' > example.py
if changed_report=$(run_sunai audit empty-input --commit HEAD); then
    printf '%s\n' 'Expected the audit to reject the edited file.' >&2
    exit 1
else
    audit_code=$?
    if [ "$audit_code" -ne 1 ]; then
        exit "$audit_code"
    fi
fi
printf '%s\n' "$changed_report" | "$python" -c '
import json
import sys

report = json.load(sys.stdin)
if report["complete"] or not report["pending"]:
    raise SystemExit("Expected pending evidence after editing the file.")
print("Edited file: audit blocked.")
for item in report["pending"]:
    print(f"- {item}")
' >&2

git show HEAD:example.py > example.py
printf '%s\n' 'Restored the reviewed file. Running the final audit.' >&2
run_sunai audit empty-input --commit HEAD
