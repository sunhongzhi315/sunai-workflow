import json
from urllib.parse import urlsplit

from .policy import unique_fields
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


def evidence_url(value):
    if not isinstance(value, str) or not value.isprintable():
        return False
    url = urlsplit(value)
    return (url.scheme == "https" and url.hostname and url.username is None
            and not url.query and not url.fragment)


def record_ci_receipt(run, state, report, path):
    if not report["complete"]:
        raise WorkflowError("finish the local commit audit before recording delivery evidence")
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict) or data.get("commit") != report["commit"]:
        raise WorkflowError("the CI receipt must name the exact audited commit")
    if not evidence_url(data.get("source")):
        raise WorkflowError("use an HTTPS evidence URL without credentials, query or fragment")
    checks = data.get("checks")
    if (not isinstance(checks, dict) or not checks or
            any(not name.strip() or not name.isprintable()
                or not isinstance(status, str) or status not in CHECK_STATES
                for name, status in checks.items())):
        raise WorkflowError("a CI receipt needs named checks with recognized results")
    state["delivery"] = {
        "candidate": report["candidate"], "commit": report["commit"],
        "source": data["source"], "checks": checks,
    }
    run.save(state)
    return ci_problems(state, report["candidate"], report["commit"])


def acceptance_problems(state, report, intact):
    required = state.get("required_acceptance")
    if not required:
        return ["acceptance: declare required cases and an environment"]
    evidence = state.get("acceptance")
    if (not evidence or evidence["candidate"] != report["candidate"]
            or evidence["commit"] != report["commit"]
            or evidence["requirements_hash"] != report["requirements_hash"]
            or evidence["environment"] != required["environment"]
            or not intact(evidence["receipt"])):
        return ["acceptance: import a current receipt for the audited commit"]
    results = evidence["cases"]
    return [f"acceptance case {case}: {results.get(case, {}).get('status', 'missing')}"
            for case in required["cases"] if results.get(case, {}).get("status") != "pass"]


def record_acceptance(run, state, report, path):
    if not report["complete"]:
        raise WorkflowError("finish the local commit audit before importing runtime acceptance")
    required = state.get("required_acceptance")
    if not required:
        raise WorkflowError("declare required acceptance cases and an environment at start")
    raw = path.read_bytes()
    data = json.loads(raw, object_pairs_hook=unique_fields)
    if (not isinstance(data, dict)
            or set(data) != {"candidate", "commit", "requirements_hash", "environment", "artifact", "cases"}
            or data["candidate"] != report["candidate"] or data["commit"] != report["commit"]
            or data["requirements_hash"] != report["requirements_hash"]
            or data["environment"] != required["environment"]):
        raise WorkflowError("acceptance must match the audited candidate, commit, requirements and environment")
    artifact = data["artifact"]
    if not isinstance(artifact, str) or not artifact.strip() or not artifact.isprintable():
        raise WorkflowError("acceptance needs a fixed runtime artifact ID")
    cases = data["cases"]
    if not isinstance(cases, dict) or set(cases) - set(required["cases"]):
        raise WorkflowError("acceptance must report only declared cases")
    for case, result in cases.items():
        if (not isinstance(result, dict) or set(result) != {"status", "evidence"}
                or result["status"] not in ("pass", "fail", "blocked")
                or not evidence_url(result["evidence"])):
            raise WorkflowError(f"acceptance case {case} needs a status and an HTTPS evidence URL")
    state["acceptance"] = {**data, "receipt": run.save_receipt("acceptance", raw)}
    run.save(state)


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
