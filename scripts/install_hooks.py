"""Install optional SunAI hooks and select a change for one Git worktree."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from install_workflow import git_root

HOOKS = ("pre-commit", "pre-push")
LAUNCHER = """#!/bin/sh
set -eu
selection=$(git rev-parse --path-format=absolute --git-path sunai/hook-change)
test -f "$selection" || exit 0
IFS= read -r change < "$selection"
exec sunai {hook} "$change"
"""


def git(target, *args, check=True):
    return subprocess.run(["git", "-C", str(target), *args], check=check,
                          capture_output=True, text=True)


def git_path(target, relative):
    return Path(git(target, "rev-parse", "--path-format=absolute", "--git-path",
                    relative).stdout.removesuffix("\n"))


def select_change(selection, change):
    selection.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False,
                                     dir=selection.parent) as file:
        temporary = Path(file.name)
        try:
            file.write(change + "\n")
            file.flush()
            os.replace(temporary, selection)
        finally:
            temporary.unlink(missing_ok=True)


def configure(target, change):
    if git_root(target) != target:
        raise ValueError("choose the root of the target Git worktree")
    selection = git_path(target, "sunai/hook-change")
    if selection.is_symlink() or selection.parent.is_symlink():
        raise ValueError("the hook selection path must not use a symbolic link")
    if change is None:
        selection.unlink(missing_ok=True)
        print("SunAI hooks disabled in this worktree.")
        return

    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", change):
        raise ValueError("invalid SunAI change ID")
    if not git_path(target, f"sunai/{change}/state.json").is_file():
        raise ValueError("create the change with sunai start before enabling hooks")
    custom = git(target, "config", "--get", "core.hooksPath", check=False)
    if custom.returncode != 1:
        raise ValueError("this repository uses a custom hooks path; integrate SunAI into its existing hooks")

    paths = {hook: git_path(target, f"hooks/{hook}") for hook in HOOKS}
    for hook, path in paths.items():
        content = LAUNCHER.format(hook=hook).encode()
        if (path.parent.is_symlink() or path.is_symlink() or
                (path.exists() and (not path.is_file() or path.read_bytes() != content
                                    or not os.access(path, os.X_OK)))):
            raise ValueError(f"existing {hook} hook needs manual reconciliation")
    for hook, path in paths.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            with path.open("xb") as file:
                file.write(LAUNCHER.format(hook=hook).encode())
            path.chmod(0o755)

    select_change(selection, change)
    print(f"SunAI hooks enabled for {change} in {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--change")
    selection.add_argument("--disable", action="store_true")
    args = parser.parse_args()
    try:
        configure(args.target.expanduser().resolve(), args.change)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"sunai hooks: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
