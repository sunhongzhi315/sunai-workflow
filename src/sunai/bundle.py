"""Install or demonstrate the workflow resources shipped with SunAI."""

import os
from pathlib import Path
import subprocess
import sys

from .repository import WorkflowError, git


DESTINATIONS = {
    "skills": Path(".agents/skills"),
    "rules": Path(".sunai/rules"),
    "templates": Path(".sunai/templates"),
}


def bundle_root():
    module = Path(__file__).resolve()
    packaged = module.with_name("_bundle")
    return packaged if packaged.is_dir() else module.parents[2]


def git_root(path):
    location = git("rev-parse", "--show-toplevel", cwd=path)
    return Path(os.fsdecode(location.removesuffix(b"\n"))).resolve()


def install(target):
    bundle = bundle_root()
    planned = []
    conflicts = []
    for folder, base in DESTINATIONS.items():
        source = bundle / folder
        if not source.is_dir():
            raise WorkflowError(f"the installed workflow bundle is missing {folder}")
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
        raise WorkflowError("existing paths need manual reconciliation:\n  " + "\n  ".join(conflicts))

    for destination, content in planned:
        destination.parent.mkdir(parents=True, exist_ok=True)
        file = destination.open("xb")
        try:
            with file:
                file.write(content)
        except OSError:
            destination.unlink(missing_ok=True)
            raise
    print(f"Installed {len(planned)} file(s) in {target}")
    print("Use .sunai/templates/AGENTS.md to incorporate the workflow into your project rules.")


def run_demo():
    script = bundle_root() / "examples" / "quickstart.sh"
    # Keep caller-specific Git paths, hooks, signing and filters out of the demo.
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                       GIT_ATTR_NOSYSTEM="1", SUNAI_DEMO_PYTHON=sys.executable)
    return subprocess.run(["sh", str(script)], env=environment).returncode
