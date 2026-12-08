"""Read GitHub Actions job outcomes for a fixed commit and print a CI receipt."""

import argparse
import json
import re
import subprocess
import sys
from urllib.parse import urlsplit


def receipt(repo, run_id, commit):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("use an owner/repository name")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("use the full commit SHA")
    result = subprocess.run(
        ["gh", "run", "view", run_id, "--repo", f"github.com/{repo}",
         "--json", "event,headSha,jobs,url"], check=True, capture_output=True, text=True,
    )
    data = json.loads(result.stdout)
    if data["headSha"] != commit:
        raise ValueError("this workflow run belongs to a different commit")
    if data["event"] != "push":
        raise ValueError("use a push-triggered workflow run to avoid a pull request merge ref")
    source = urlsplit(data["url"])
    expected = f"/{repo}/actions/runs/{run_id}"
    if (source.scheme != "https" or source.netloc != "github.com"
            or source.path.casefold() != expected.casefold() or source.query or source.fragment):
        raise ValueError("the workflow returned an unexpected evidence URL")
    checks = {}
    for job in data["jobs"]:
        name = job["name"]
        if name in checks:
            raise ValueError(f"ambiguous job name: {name}")
        checks[name] = job["conclusion"] or "pending"
    if not checks:
        raise ValueError("the workflow has not registered any jobs")
    return {"commit": commit, "source": data["url"], "checks": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("run_id", type=int)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    try:
        data = receipt(args.repo, str(args.run_id), args.commit)
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as error:
        print(f"CI receipt: {error}", file=sys.stderr)
        return 1
    print(json.dumps(data, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
