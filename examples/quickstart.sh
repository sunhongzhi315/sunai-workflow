#!/bin/sh
set -eu

example_dir=$(mktemp -d)
trap 'rm -rf "$example_dir"' EXIT
cd "$example_dir"
git init -q
git config --local user.name "shzai example"
git config --local user.email "example@example.com"
git config --local commit.gpgsign false
printf '__pycache__/\n' > .gitignore
printf 'def average(values):\n    return sum(values) / len(values)\n' > example.py
git add .gitignore example.py
git commit -qm "Set up an example project"

cat > design.md <<'PLAN'
# Handle empty input

Return zero for an empty list. Preserve the result for nonempty input.
PLAN

shzai start empty-input --spec design.md --scenario empty-list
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

shzai tdd empty-input empty-list red --expect 'AssertionError: empty list raised' -- python3 -m unittest -v test_example
printf 'def average(values):\n    if not values:\n        return 0\n    return sum(values) / len(values)\n' > example.py
shzai tdd empty-input empty-list green -- python3 -m unittest -v test_example
printf 'def average(values):\n    return sum(values) / len(values) if values else 0\n' > example.py
shzai tdd empty-input empty-list refactor -- python3 -m unittest -v test_example
shzai check empty-input test -- python3 -m unittest discover -v
candidate=$(shzai status empty-input | python3 -c 'import json, sys; print(json.load(sys.stdin)["candidate"])')
shzai review empty-input --candidate "$candidate" --by example-reviewer \
  --note "Example review of empty and nonempty inputs and the scoped diff."
git add design.md example.py test_example.py
git commit -qm "Handle empty input"
shzai audit empty-input --commit HEAD
