import argparse
from contextlib import suppress
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time

from .repository import Repository, Run, WorkflowError, digest_file

STEPS = ("red", "green", "refactor")
RISKS = ("security", "compatibility", "integration", "isolation")
BASE_GATES = ("test", "docs")
EXTRA_GATES = ("lint", "build", *RISKS)


def slug(value):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", value):
        raise argparse.ArgumentTypeError("use 1–80 lowercase letters, digits or hyphens")
    return value


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("use a positive integer")
    return number


def profile_arguments(parser):
    parser.add_argument("--files", type=positive, default=1, help="estimated files affected")
    parser.add_argument("--modules", type=positive, default=1)
    parser.add_argument("--owners", type=positive, default=1)
    parser.add_argument("--contract", action="store_true", help="adds or changes a public contract")
    parser.add_argument("--migration", action="store_true")
    parser.add_argument("--architecture", action="store_true")
    parser.add_argument("--release", action="store_true", help="requires an independent release")
    parser.add_argument("--kind", choices=("code", "docs"), default="code")
    parser.add_argument("--risk", choices=RISKS, action="append", default=[])
    parser.add_argument("--require", choices=EXTRA_GATES, action="append", default=[])


def parser_for_cli():
    parser = argparse.ArgumentParser(prog="sunai", description="Plan and verify a development change.")
    tasks = parser.add_subparsers(dest="task", required=True)
    tasks.add_parser("doctor", help="inspect Git and this worktree without creating a run")
    profile_arguments(tasks.add_parser("classify", help="show the mode and required checks"))
    start = tasks.add_parser("start", help="record a reviewed plan for a change")
    start.add_argument("change", type=slug)
    profile_arguments(start)
    start.add_argument("--base", default="HEAD", help="Git commit or ref used for review")
    start.add_argument("--spec", required=True, help="repository-relative plan and acceptance criteria")
    start.add_argument("--artifact", action="append", default=[], metavar="PATH",
                       help="freeze another reviewed file, such as a design; repeat as needed")
    start.add_argument("--scenario", type=slug, action="append", default=[])
    tdd = tasks.add_parser("tdd", help="record a scenario test run; put its argv after --")
    tdd.add_argument("change", type=slug)
    tdd.add_argument("scenario", type=slug)
    tdd.add_argument("step", choices=STEPS)
    tdd.add_argument("--expect", help="regular expression matching the intended red assertion")
    tdd.add_argument("--timeout", type=positive, default=300)
    check = tasks.add_parser("check", help="run a check; put its argv after --")
    check.add_argument("change", type=slug)
    check.add_argument("gate", choices=(*BASE_GATES, *EXTRA_GATES))
    check.add_argument("--timeout", type=positive, default=300)
    review = tasks.add_parser("review", help="record a review of the candidate shown by status")
    review.add_argument("change", type=slug)
    review.add_argument("--candidate", required=True)
    review.add_argument("--by", required=True, help="reviewer name or GitHub login")
    review.add_argument("--note", required=True, help="review findings and disposition")
    tasks.add_parser("status", help="show evidence and pending work").add_argument("change", type=slug)
    audit = tasks.add_parser("audit", help="check completion and optionally verify a commit")
    audit.add_argument("change", type=slug)
    audit.add_argument("--commit", help="commit or ref that must match the audited file snapshot")
    return parser


def classify(args):
    if args.owners > 1 or args.contract or args.migration or args.architecture or args.release:
        mode = "full"
    elif args.modules > 1 or args.files >= 10:
        mode = "delta"
    else:
        mode = "lite"
    gates = {("docs" if args.kind == "docs" else "test"), *args.risk, *args.require}
    return {"mode": mode, "gates": sorted(gates, key=lambda gate: (gate not in BASE_GATES, gate))}


def start(repo, run, args):
    if run.state_path.exists():
        raise WorkflowError("change already exists; use status to resume")
    if args.kind == "code" and not args.scenario:
        raise WorkflowError("supply at least one --scenario for a code change")
    if len(set(args.scenario)) != len(args.scenario):
        raise WorkflowError("scenario names must be unique")
    spec = Path(args.spec).as_posix()
    artifacts = [Path(path).as_posix() for path in args.artifact]
    if spec in artifacts or len(set(artifacts)) != len(artifacts):
        raise WorkflowError("the spec and additional artifacts must be distinct files")
    state = {
        "version": 1,
        **classify(args),
        "base": repo.commit(args.base),
        "spec": spec,
        "spec_hash": repo.specification(spec),
        "artifacts": {path: repo.specification(path) for path in artifacts},
        "scenarios": {scenario: [] for scenario in args.scenario},
        "checks": {},
        "review": None,
    }
    run.save(state)
    print(json.dumps({"change": args.change, "runtime": str(run.directory),
                      "mode": state["mode"], "gates": state["gates"]}, indent=2))


def run_command(repo, run, command, timeout):
    candidate = repo.snapshot()
    begun = time.monotonic()
    with tempfile.NamedTemporaryFile(prefix="run-", suffix=".log",
                                     dir=run.directory, delete=False) as log:
        log_path = Path(log.name)
        print(f"Log: {log_path}", file=sys.stderr)
        with subprocess.Popen(command, cwd=repo.root, stdout=log,
                              stderr=subprocess.STDOUT, start_new_session=True) as process:
            try:
                code = process.wait(timeout=timeout)
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
                with suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                if isinstance(error, KeyboardInterrupt):
                    raise
                raise WorkflowError(f"command timed out after {timeout} seconds") from error
    if candidate != repo.snapshot():
        raise WorkflowError("candidate changed during the command; rerun on a stable working tree")
    return {"command": command, "candidate": candidate, "exit_code": code,
            "seconds": round(time.monotonic() - begun, 3), "log": log_path.name,
            "log_hash": digest_file(log_path)}


def record_scenario(repo, run, state, args, command):
    history = state["scenarios"].get(args.scenario)
    if history is None:
        raise WorkflowError(f"scenario was not declared in the plan: {args.scenario}")
    position = STEPS.index(args.step)
    if position != len(history) and not (position == 2 and len(history) == 3):
        raise WorkflowError(f"scenario {args.scenario} must run red, green, refactor in order")
    if history and command != history[0]["command"]:
        raise WorkflowError("use the same test command for all scenario steps")
    if (args.step == "red") != bool(args.expect):
        raise WorkflowError("provide --expect for red only")
    expected = re.compile(args.expect) if args.expect else None
    if position < len(history):
        history.pop()
        run.save(state)
    record = run_command(repo, run, command, args.timeout)
    code = record["exit_code"]
    if expected:
        output = (run.directory / record["log"]).read_text(encoding="utf-8", errors="replace")
        if code <= 0 or code >= 126 or not expected.search(output):
            raise WorkflowError("red requires a normal test failure matching --expect")
    elif code:
        raise WorkflowError(f"{args.step} test returned exit code {code}")
    history.append(record)
    run.save(state)


def record_check(repo, run, state, args, command):
    if args.gate in state["checks"]:
        del state["checks"][args.gate]
        run.save(state)
    record = run_command(repo, run, command, args.timeout)
    if record["exit_code"]:
        raise WorkflowError(f"{args.gate} check returned exit code {record['exit_code']}")
    state["checks"][args.gate] = record
    run.save(state)


def record_review(repo, run, state, args):
    if args.candidate != repo.snapshot():
        raise WorkflowError("candidate changed; review the current candidate before recording approval")
    if not args.by.strip() or not args.note.strip():
        raise WorkflowError("provide the reviewer and a review note")
    state["review"] = {"candidate": args.candidate, "by": args.by, "note": args.note}
    run.save(state)


def intact_log(run, record):
    path = run.directory / record["log"]
    return path.is_file() and digest_file(path) == record["log_hash"]


def frozen_input_problems(repo, state):
    inputs = [("spec", state["spec"], state["spec_hash"])]
    inputs.extend(("artifact", path, expected)
                  for path, expected in state.get("artifacts", {}).items())
    problems = []
    for kind, path, expected in inputs:
        try:
            if repo.specification(path) == expected:
                continue
        except WorkflowError:
            pass
        problems.append(f"{kind} changed or missing: {path}; start the revised plan with a new change ID")
    return problems


def report(repo, run, state, commit=None):
    candidate = repo.snapshot()
    pending = frozen_input_problems(repo, state)
    for scenario, history in state["scenarios"].items():
        if len(history) < len(STEPS):
            pending.append(f"scenario {scenario}: run {STEPS[len(history)]}")
        elif not all(intact_log(run, record) for record in history):
            pending.append(f"scenario {scenario}: evidence missing or changed")
        elif history[-1]["candidate"] != candidate:
            pending.append(f"scenario {scenario}: rerun refactor on the current candidate")
    for gate in state["gates"]:
        record = state["checks"].get(gate)
        if not record or record["candidate"] != candidate or not intact_log(run, record):
            pending.append(f"check {gate}: run on the current candidate")
    if not state["review"] or state["review"]["candidate"] != candidate:
        pending.append("review: record approval of the current candidate")
    if commit and repo.committed_snapshot(commit) != candidate:
        pending.append("commit does not contain the exact audited working tree files")
    result = {"complete": not pending, "candidate": candidate, "pending": pending, **state}
    if commit:
        result["commit"] = commit
    return result


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    options, separator, command = argv, False, []
    if "--" in argv:
        index = argv.index("--")
        options, separator, command = argv[:index], True, argv[index + 1:]
    parser = parser_for_cli()
    args = parser.parse_args(options)
    needs_command = args.task in ("check", "tdd")
    if needs_command and not command:
        parser.error("pass a command after --")
    if not needs_command and separator:
        parser.error("only check and tdd accept a command after --")
    if args.task == "classify":
        print(json.dumps(classify(args)))
        return 0

    try:
        repo = Repository()
        if args.task == "doctor":
            print(json.dumps({
                "root": str(repo.root),
                "runtime": str(repo.runtime),
                "git": repo.git("version").decode().strip(),
                "working_tree_dirty": bool(repo.git("status", "--porcelain=v1", "-z")),
            }, indent=2))
            return 0
        run = Run(repo, args.change)
        if args.task != "start" and not run.state_path.exists():
            raise WorkflowError("change not found in this worktree; run sunai start")
        with run.lock():
            if args.task == "start":
                start(repo, run, args)
                return 0
            state = run.load()
            if args.task in ("status", "audit"):
                ref = getattr(args, "commit", None)
                result = report(repo, run, state, repo.commit(ref) if ref else None)
                print(json.dumps(result, indent=2))
                return int(args.task == "audit" and not result["complete"])
            problems = frozen_input_problems(repo, state)
            if problems:
                raise WorkflowError("\n".join(problems))
            if args.task == "tdd":
                record_scenario(repo, run, state, args, command)
            elif args.task == "check":
                record_check(repo, run, state, args, command)
            else:
                record_review(repo, run, state, args)
    except KeyboardInterrupt:
        print("sunai: interrupted", file=sys.stderr)
        return 130
    except (WorkflowError, OSError, ValueError, re.error) as error:
        print(f"sunai: {error}", file=sys.stderr)
        return 2
    return 0
