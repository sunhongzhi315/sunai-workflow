import json
from urllib.parse import urlsplit

from .repository import WorkflowError

CHECK_STATES = {
    "success", "failure", "cancelled", "skipped", "neutral", "timed_out",
    "action_required", "stale", "startup_failure", "pending",
}


def ci_problems(state, candidate, commit):
    receipt = state.get("delivery")
    if not receipt or receipt["candidate"] != candidate or receipt["commit"] != commit:
        return ["CI: import a receipt for the exact audited commit"]
    checks = receipt["checks"]
    required = state.get("required_ci", []) or list(checks)
    return [f"CI check {name}: {checks.get(name, 'missing')}"
            for name in required if checks.get(name) != "success"]


def record_ci_receipt(run, state, report, path):
    if not report["complete"]:
        raise WorkflowError("finish the local commit audit before recording delivery evidence")
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict) or data.get("commit") != report["commit"]:
        raise WorkflowError("the CI receipt must name the exact audited commit")
    source = data.get("source")
    if not isinstance(source, str):
        raise WorkflowError("a CI receipt needs a public evidence URL")
    url = urlsplit(source)
    if (url.scheme != "https" or not url.hostname or url.username is not None
            or url.query or url.fragment):
        raise WorkflowError("use an HTTPS evidence URL without credentials, query or fragment")
    checks = data.get("checks")
    if (not isinstance(checks, dict) or not checks or
            any(not name.strip() or not name.isprintable()
                or not isinstance(status, str) or status not in CHECK_STATES
                for name, status in checks.items())):
        raise WorkflowError("a CI receipt needs named checks with recognized results")
    state["delivery"] = {
        "candidate": report["candidate"], "commit": report["commit"],
        "source": source, "checks": checks,
    }
    run.save(state)
    return ci_problems(state, report["candidate"], report["commit"])


def merge_preview(repo, source, target):
    source = repo.commit(source)
    target = repo.commit(target)
    drivers = repo.git_result("config", "--get-regexp", r"^merge\..*\.driver$")
    if drivers.returncode != 1:
        raise WorkflowError("merge preview requires a repository without external merge drivers")
    renormalize = repo.git_result("config", "--type=bool", "--get", "merge.renormalize")
    if renormalize.returncode != 1 and renormalize.stdout.strip() != b"false":
        raise WorkflowError("merge preview requires merge renormalization to be disabled")
    bases = repo.git("merge-base", "--all", target, source).decode().splitlines()
    result = repo.git_result("-c", "merge.renormalize=false", "-c", "core.fsmonitor=false",
                             "merge-tree", "--write-tree", "--name-only", "--no-messages",
                             "-z", target, source)
    if result.returncode not in (0, 1):
        raise WorkflowError(result.stderr.decode(errors="replace").strip() or
                            "git merge-tree failed; check the Git version and refs")
    fields = result.stdout.decode(errors="replace").rstrip("\0").split("\0")
    return {
        "source": source, "target": target, "merge_bases": bases,
        "clean": result.returncode == 0, "tree": fields[0],
        "conflicts": [path for path in fields[1:] if path],
    }
