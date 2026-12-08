"""Check that each requirement has named scenarios and a verification entry point."""

import argparse
import json
from pathlib import Path
import sys


def check(data):
    if not isinstance(data, dict) or set(data) != {"requirements", "scenarios"}:
        raise ValueError("matrix needs requirements and scenarios")
    requirements = data["requirements"]
    scenarios = data["scenarios"]
    if not isinstance(requirements, list) or not requirements or not all(
            isinstance(name, str) and name.strip() for name in requirements):
        raise ValueError("requirements must be a nonempty list of IDs")
    if len(set(requirements)) != len(requirements):
        raise ValueError("requirement IDs must be unique")
    if not isinstance(scenarios, list):
        raise ValueError("scenarios must be a list")
    known = set(requirements)
    covered = set()
    seen = set()
    for item in scenarios:
        if not isinstance(item, dict) or set(item) != {"id", "covers", "verification"}:
            raise ValueError("each scenario needs id, covers and verification")
        name = item["id"]
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError("scenario IDs must be nonempty and unique")
        verification = item["verification"]
        if not isinstance(verification, str) or not verification.strip():
            raise ValueError(f"scenario {name} needs a verification entry point")
        references = item["covers"]
        if not isinstance(references, list) or not references or not all(
                isinstance(ref, str) and ref in known for ref in references):
            raise ValueError(f"scenario {name} must cover known requirements")
        covered.update(references)
        seen.add(name)
    missing = known - covered
    if missing:
        raise ValueError("requirements without scenarios: " + ", ".join(sorted(missing)))
    return len(known), len(seen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    args = parser.parse_args()
    try:
        requirements, scenarios = check(json.loads(args.matrix.read_bytes()))
    except (ValueError, OSError) as error:
        print(f"traceability: {error}", file=sys.stderr)
        return 1
    print(f"Verified {requirements} requirements across {scenarios} scenarios.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
