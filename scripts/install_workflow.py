"""Install the portable SunAI workflow bundle into an existing Git worktree."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sunai.bundle import git_root, install
from sunai.repository import WorkflowError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="root directory of the target Git worktree")
    args = parser.parse_args()
    try:
        target = args.target.expanduser().resolve()
        if not target.is_dir() or git_root(target) != target:
            raise ValueError("choose the root directory of the target Git worktree")
        install(target)
    except (ValueError, OSError, WorkflowError) as error:
        print(f"sunai bundle: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
