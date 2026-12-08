"""Install the portable SunAI workflow bundle into an existing Git worktree."""

import argparse
from pathlib import Path
import subprocess
import sys

BUNDLE = Path(__file__).resolve().parents[1]
DESTINATIONS = {
    "skills": Path(".agents/skills"),
    "rules": Path(".sunai/rules"),
    "templates": Path(".sunai/templates"),
}


def git_root(path):
    result = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
        check=True, capture_output=True, text=True,
    )
    return Path(result.stdout.removesuffix("\n")).resolve()


def install(target):
    if not target.is_dir() or git_root(target) != target:
        raise ValueError("choose the root directory of the target Git worktree")

    planned = []
    conflicts = []
    for folder, base in DESTINATIONS.items():
        source = BUNDLE / folder
        allowed = {".md", ".json"} if folder == "rules" else {".md"}
        for item in sorted(path for path in source.rglob("*")
                           if path.is_file() and path.suffix in allowed):
            relative = base / item.relative_to(source)
            destination = target / relative
            if any(path.is_symlink() for path in (destination, *destination.parents)
                   if path.is_relative_to(target)):
                conflicts.append(str(relative))
                continue
            if any(path.exists() and not path.is_dir()
                   for path in destination.parents if path.is_relative_to(target)):
                conflicts.append(str(relative))
                continue
            content = item.read_bytes()
            if destination.exists():
                if not destination.is_file() or destination.read_bytes() != content:
                    conflicts.append(str(relative))
            else:
                planned.append((destination, content))

    if conflicts:
        raise ValueError("existing paths need manual reconciliation:\n  " +
                         "\n  ".join(conflicts))

    for destination, content in planned:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as file:
            file.write(content)
    return len(planned)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="root directory of the target Git worktree")
    args = parser.parse_args()
    try:
        target = args.target.expanduser().resolve()
        copied = install(target)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"sunai bundle: {error}", file=sys.stderr)
        return 1
    print(f"Installed {copied} file(s) in {target}")
    print("Use .sunai/templates/AGENTS.md to incorporate the workflow into your project rules.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
