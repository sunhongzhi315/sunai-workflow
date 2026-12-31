import argparse
from contextlib import suppress
from html import escape
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time

from .bundle import git_root, install, run_demo
from .context import PHASES, load_context
from .delivery import (acceptance_problems, ci_problems, merge_preview,
                       record_acceptance, record_ci_receipt)
from .go_evidence import named_go_passes, validate_go_command
from .lifecycle import (STEPS, archive, current_stage, decision_problems, metrics,
                        record_decision, render, requirements_hash, reset_scenario,
                        scenario_history_hash, scenario_queue)
from .policy import (IDENTIFIER, environment_key, load_policy, normalize_scope,
                     outside_scope, receipt_digest, scope_report, unique_fields)
from .repository import Repository, Run, WorkflowError, command_environment, digest_file, fingerprint
from .source_lookup import SUFFIXES, lookup
from .storage import load_storage_contract, record_storage, storage_evidence

RISKS = ("security", "compatibility", "integration", "isolation")
BASE_GATES = ("test", "docs")
EXTRA_GATES = ("lint", "build", *RISKS)


def slug(value):
    if not IDENTIFIER.fullmatch(value):
        raise argparse.ArgumentTypeError("use 1–80 lowercase letters, digits or hyphens")
    return value


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("use a positive integer")
    return number


def go_test_name(value):
    package, separator, test = value.partition(":")
    if not separator or not package.strip() or not test.strip() or not value.isprintable():
        raise argparse.ArgumentTypeError("use an import path and test name as PACKAGE:TEST")
    return value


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
    tasks.add_parser("demo", help="run the complete example in a temporary Git repository")
    initialize = tasks.add_parser("init", help="install skills, rules and templates into a Git worktree")
    initialize.add_argument("path", nargs="?", default=Path("."), type=Path,
                            help="a directory in the target worktree, defaulting to this directory")
    tasks.add_parser("doctor", help="inspect Git and this worktree without creating a run")
    profile_arguments(tasks.add_parser("classify", help="show the mode and required checks"))
    context = tasks.add_parser("context", help="list or read the installed reference files for a phase")
    context.add_argument("phase", choices=PHASES)
    context.add_argument("--show", action="store_true", help="include reference file contents")
    find = tasks.add_parser("lookup", help="suggest current worktree paths from a local source index")
    find.add_argument("--index", required=True, metavar="PATH", help="repository-relative JSON index")
    find.add_argument("--kind", required=True, choices=SUFFIXES)
    find.add_argument("terms", nargs="+", metavar="TERM")
    start = tasks.add_parser("start", help="record a reviewed plan for a change")
    start.add_argument("change", type=slug)
    profile_arguments(start)
    start.add_argument("--base", help="Git commit or ref used for review, defaulting to the current base")
    start.add_argument("--spec", required=True, help="repository-relative plan and acceptance criteria")
    start.add_argument("--artifact", action="append", default=[], metavar="PATH",
                       help="freeze another reviewed file, such as a design; repeat as needed")
    start.add_argument("--storage-contract", metavar="PATH",
                       help="freeze a JSON write contract and require a reviewed sample")
    start.add_argument("--scope", action="append", default=[], metavar="PATH",
                       help="allow a literal file or a directory ending in /; repeat as needed")
    start.add_argument("--policy", metavar="PATH", help="freeze a JSON project check policy")
    start.add_argument("--require-review-receipt", action="store_true",
                       help="require a passing structured review receipt")
    start.add_argument("--require-knowledge", action="store_true",
                       help="require a knowledge decision at local completion")
    start.add_argument("--require-ci", action="append", default=[], metavar="JOB",
                       help="name a CI job required when auditing delivery; repeat as needed")
    start.add_argument("--require-acceptance", action="append", type=slug, default=[], metavar="CASE",
                       help="require a runtime acceptance case at delivery; repeat as needed")
    start.add_argument("--acceptance-environment", type=slug, metavar="ENVIRONMENT",
                       help="identify the planned environment for runtime acceptance")
    start.add_argument("--restart-reason", metavar="REASON",
                       help="archive the previous run under this change and start a fresh plan")
    start.add_argument("--scenario", type=slug, action="append", default=[])
    start.add_argument("--existing-scenario", type=slug, action="append", default=[],
                       help="mark a declared scenario as tracking approved existing behavior")
    start.add_argument("--require-characterization-approval", action="store_true",
                       help="require a scoped approval receipt and current checks for existing behavior")
    tdd = tasks.add_parser("tdd", help="record a scenario test run; put its argv after --")
    tdd.add_argument("change", type=slug)
    tdd.add_argument("scenario", type=slug)
    tdd.add_argument("step", choices=STEPS)
    tdd.add_argument("--expect", help="regular expression matching the intended red assertion")
    tdd.add_argument("--timeout", type=positive, default=300)
    forward = tasks.add_parser("characterize", help="run a forward test for approved existing behavior")
    forward.add_argument("change", type=slug)
    forward.add_argument("scenario", type=slug)
    forward.add_argument("--by", help="who approved treating this as existing behavior")
    forward.add_argument("--note", help="why a historical red run is unavailable")
    forward.add_argument("--approval", type=Path, help="JSON approval for specific existing scenarios")
    forward.add_argument("--timeout", type=positive, default=300)
    check = tasks.add_parser("check", help="run a check; put its argv after --")
    check.add_argument("change", type=slug)
    check.add_argument("gate", choices=(*BASE_GATES, *EXTRA_GATES))
    check.add_argument("--timeout", type=positive, default=300)
    check.add_argument("--require-go-test", action="append", type=go_test_name, default=[],
                       metavar="PACKAGE:TEST", help="require a named pass from go test -json; repeat as needed")
    verify = tasks.add_parser("verify", help="run the frozen policy's project checks")
    verify.add_argument("change", type=slug)
    verify.add_argument("--gate", action="append", type=slug, help="only run selected policy gates")
    verify.add_argument("--reuse", action="store_true",
                        help="reuse intact evidence for the same candidate and execution environment")
    storage = tasks.add_parser("storage-check", help="validate a private JSON write sample")
    storage.add_argument("change", type=slug)
    storage.add_argument("--sample", required=True, metavar="PATH")
    review = tasks.add_parser("review", help="record a review of the candidate shown by status")
    review.add_argument("change", type=slug)
    review.add_argument("--candidate")
    review.add_argument("--by", help="reviewer name or GitHub login")
    review.add_argument("--note", help="review findings and disposition")
    review.add_argument("--report", type=Path, help="JSON review receipt for this candidate")
    knowledge = tasks.add_parser("knowledge", help="record whether this change has reusable learning")
    knowledge.add_argument("change", type=slug)
    decision = knowledge.add_mutually_exclusive_group(required=True)
    decision.add_argument("--note", help="verified reusable finding and where it was recorded")
    decision.add_argument("--none", action="store_true", help="record that no durable update applies")
    decide = tasks.add_parser("decision", help="record a private question or its agreed answer")
    decide.add_argument("change", type=slug)
    decide.add_argument("decision", type=slug)
    choice = decide.add_mutually_exclusive_group(required=True)
    choice.add_argument("--question")
    choice.add_argument("--answer")
    reset = tasks.add_parser("scenario-reset", help="archive and reset a scenario for a fresh red run")
    reset.add_argument("change", type=slug)
    reset.add_argument("scenario", type=slug)
    reset.add_argument("--reason", required=True)
    recheck = tasks.add_parser("scenario-revalidate", help="rerun a historical scenario with independent review")
    recheck.add_argument("change", type=slug)
    recheck.add_argument("scenario", type=slug)
    recheck.add_argument("--report", type=Path, required=True)
    recheck.add_argument("--timeout", type=positive, default=300)
    tasks.add_parser("scenario-plan", help="show the next step for each scenario").add_argument("change", type=slug)
    tasks.add_parser("history", help="list archived revisions in the current worktree").add_argument("change", type=slug)
    tasks.add_parser("metrics", help="summarize recorded command work").add_argument("change", type=slug)
    handoff = tasks.add_parser("render", help="render a Markdown handoff from the current audit")
    handoff.add_argument("change", type=slug)
    handoff.add_argument("--commit", help="verify the handoff against this commit")
    handoff.add_argument("--format", choices=("markdown", "html"), default="markdown")
    delivery = tasks.add_parser("delivery", help="import CI evidence for the exact audited commit")
    delivery.add_argument("change", type=slug)
    delivery.add_argument("--commit", required=True)
    delivery.add_argument("--report", type=Path, required=True)
    acceptance = tasks.add_parser("acceptance", help="import runtime case results for the audited commit")
    acceptance.add_argument("change", type=slug)
    acceptance.add_argument("--commit", required=True)
    acceptance.add_argument("--report", type=Path, required=True)
    merge = tasks.add_parser("merge-check", help="preview merge conflicts for fixed Git refs")
    merge.add_argument("--source", required=True)
    merge.add_argument("--target", required=True)
    tasks.add_parser("status", help="show evidence and pending work").add_argument("change", type=slug)
    tasks.add_parser("plan", help="summarize configured checks and pending work").add_argument("change", type=slug)
    tasks.add_parser("scope", help="compare the candidate with the frozen base and scope").add_argument("change", type=slug)
    edit = tasks.add_parser("guard-edit", help="check frozen inputs and the scope of requested edits")
    edit.add_argument("change", type=slug)
    edit.add_argument("paths", nargs="+")
    tasks.add_parser("pre-commit", help="guard the staged commit from a Git hook").add_argument("change", type=slug)
    tasks.add_parser("pre-push", help="audit the branch commits received on Git hook stdin").add_argument("change", type=slug)
    audit = tasks.add_parser("audit", help="check completion and optionally verify a commit")
    audit.add_argument("change", type=slug)
    audit.add_argument("--commit", help="commit or ref that must match the audited file snapshot")
    audit.add_argument("--delivery", action="store_true", help="also verify CI evidence for --commit")
    audit.add_argument("--acceptance", action="store_true", help="also verify runtime cases for --commit")
    return parser


def classify(args):
    if args.owners > 1 or args.contract or args.migration or args.architecture or args.release:
        mode = "full"
    elif args.modules > 1 or args.files >= 10:
        mode = "delta"
    else:
        mode = "lite"
    gates = {("docs" if args.kind == "docs" else "test"), *args.risk, *args.require}
    return {"mode": mode, "gates": sorted_gates(gates)}


def sorted_gates(gates):
    return sorted(gates, key=lambda gate: (gate not in BASE_GATES, gate))


def start(repo, run, args):
    prior = run.state_path.exists()
    if prior and args.restart_reason is None:
        raise WorkflowError("change already exists; use status to resume or supply --restart-reason")
    if args.restart_reason is not None and (not prior or not args.restart_reason.strip()):
        raise WorkflowError("a restart needs an existing change and a nonempty reason")
    previous = run.load() if prior else {}
    if args.kind == "code" and not args.scenario:
        raise WorkflowError("supply at least one --scenario for a code change")
    if len(set(args.scenario)) != len(args.scenario):
        raise WorkflowError("scenario names must be unique")
    if set(args.existing_scenario) - set(args.scenario):
        raise WorkflowError("existing scenarios must also be declared with --scenario")
    spec = Path(args.spec).as_posix()
    artifacts = [Path(path).as_posix() for path in args.artifact or previous.get("artifacts", {})]
    previous_storage = previous.get("storage_contract")
    storage = args.storage_contract or previous_storage
    if storage:
        storage = Path(storage).as_posix()
        if not args.artifact and previous_storage in artifacts and storage != previous_storage:
            artifacts.remove(previous_storage)
        if storage not in artifacts:
            artifacts.append(storage)
    if spec in artifacts or len(set(artifacts)) != len(artifacts):
        raise WorkflowError("the spec and additional artifacts must be distinct files")
    scope = sorted({normalize_scope(path) for path in args.scope or previous.get("scope", [])})
    base = repo.commit(args.base or previous.get("base", "HEAD"))
    if prior and base != previous["base"]:
        raise WorkflowError("use a new change ID to select a different audit base")
    if outside_scope(scope, previous.get("scope", [])):
        raise WorkflowError("use a new change ID to expand an approved file scope")
    profile = classify(args)
    modes = ("lite", "delta", "full")
    profile["mode"] = max(profile["mode"], previous.get("mode", "lite"), key=modes.index)
    profile["gates"] = sorted_gates(set(profile["gates"]) | set(previous.get("gates", [])))
    state = {
        "version": 1,
        **profile,
        "base": base,
        "spec": spec,
        "spec_hash": repo.specification(spec),
        "artifacts": {path: repo.specification(path) for path in artifacts},
        "scenarios": {scenario: [] for scenario in args.scenario},
        "checks": {},
        "review": None,
    }
    if previous.get("decisions"):
        state["decisions"] = previous["decisions"]
    if scope:
        state["scope"] = scope
    existing = set(args.existing_scenario) | (set(previous.get("existing_scenarios", [])) & set(args.scenario))
    if existing:
        state["existing_scenarios"] = sorted(existing)
    if args.require_characterization_approval or previous.get("characterization_approval_required"):
        if args.require_characterization_approval and not existing:
            raise WorkflowError("declare an existing scenario before requiring characterization approval")
        state["characterization_approval_required"] = True
    policy_path = args.policy or previous.get("policy", {}).get("path")
    if policy_path:
        path = Path(policy_path).as_posix()
        if path == spec or path in artifacts:
            raise WorkflowError("the policy path must be separate from the spec and artifacts")
        state["policy"] = load_policy(repo, path)
        if previous.get("policy") and state["policy"] != previous["policy"]:
            raise WorkflowError("use a new change ID to revise the frozen check policy")
        state["gates"] = sorted_gates(set(state["gates"]) | state["policy"]["gates"].keys())
    if storage:
        load_storage_contract(repo, storage, state["artifacts"][storage])
        state["storage_contract"] = storage
    if storage or args.require_review_receipt or previous.get("review_receipt_required"):
        state["review_receipt_required"] = True
    if args.require_knowledge or previous.get("knowledge_required"):
        state["knowledge_required"] = True
    required_ci = set(args.require_ci) | set(previous.get("required_ci", []))
    if required_ci:
        if any(not job.strip() or not job.isprintable() for job in required_ci):
            raise WorkflowError("required CI jobs need printable names")
        state["required_ci"] = sorted(required_ci)
    old_acceptance = previous.get("required_acceptance", {})
    environment = args.acceptance_environment or old_acceptance.get("environment")
    cases = set(args.require_acceptance) | set(old_acceptance.get("cases", []))
    if old_acceptance and environment != old_acceptance["environment"]:
        raise WorkflowError("use a new change ID to change the acceptance environment")
    if bool(environment) != bool(cases):
        raise WorkflowError("supply an acceptance environment and at least one required case")
    if cases:
        state["required_acceptance"] = {"environment": environment, "cases": sorted(cases)}
    if prior:
        archive(run, previous, args.restart_reason, "restart")
    run.save(state)
    print(json.dumps({"change": args.change, "runtime": str(run.directory),
                      "mode": state["mode"], "gates": state["gates"]}, indent=2))


def run_command(repo, run, command, timeout, target=None):
    candidate = repo.snapshot()
    if target is not None and candidate != target:
        raise WorkflowError("candidate changed before command execution")
    begun = time.monotonic()
    with tempfile.NamedTemporaryFile(prefix="run-", suffix=".log",
                                     dir=run.directory, delete=False) as log:
        log_path = Path(log.name)
        print(f"Log: {log_path}", file=sys.stderr)
        with subprocess.Popen(command, cwd=repo.root, stdout=log,
                              stderr=subprocess.STDOUT, env=command_environment(),
                              start_new_session=True) as process:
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
    if args.scenario in state.get("existing_scenarios", []):
        raise WorkflowError("use characterize for this approved existing scenario")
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
    environment = None
    with suppress(OSError, WorkflowError):
        environment = environment_key(repo, [command])
    if position < len(history):
        history.pop()
        state.get("scenario_rechecks", {}).pop(args.scenario, None)
        run.save(state)
    record = run_command(repo, run, command, args.timeout)
    if environment is not None:
        record["environment"] = environment
    code = record["exit_code"]
    if expected:
        output = (run.directory / record["log"]).read_text(encoding="utf-8", errors="replace")
        if code <= 0 or code >= 126 or not expected.search(output):
            raise WorkflowError("red requires a normal test failure matching --expect")
        record["expected_failure"] = args.expect
    elif code:
        raise WorkflowError(f"{args.step} test returned exit code {code}")
    history.append(record)
    run.save(state)


def revalidate_scenario(repo, run, state, args):
    problems = decision_problems(state)
    if problems:
        raise WorkflowError("\n".join(problems))
    history = state["scenarios"].get(args.scenario, [])
    candidate = repo.snapshot()
    if (len(history) != len(STEPS) or history[-1]["candidate"] == candidate
            or not all(intact_log(run, item) for item in history)):
        raise WorkflowError("revalidation requires a complete historical cycle with intact logs")
    command = history[-1]["command"]
    environment = environment_key(repo, [command])
    red, green, refactor = history
    expected = red.get("expected_failure")
    if (any(item["command"] != command or item.get("environment") != environment for item in history)
            or not 0 < red["exit_code"] < 126 or green["exit_code"] or refactor["exit_code"]
            or not expected or not re.search(expected, (run.directory / red["log"]).read_text(
                encoding="utf-8", errors="replace"))):
        raise WorkflowError("revalidation requires the original assertion, command and execution environment")
    raw = args.report.read_bytes()
    data = json.loads(raw, object_pairs_hook=unique_fields)
    history_hash = scenario_history_hash(state, history)
    if (not isinstance(data, dict) or data.get("scenario") != args.scenario
            or data.get("candidate") != candidate or data.get("history_hash") != history_hash
            or data.get("requirements_unchanged") is not True or data.get("assertions_unchanged") is not True
            or data.get("decision") != "pass" or data.get("blocking") != []):
        raise WorkflowError("use a passing independent review for the current candidate and exact cycle")
    by, implementer, note = (data.get(key) for key in ("by", "implementer", "note"))
    if not all(isinstance(value, str) and value.strip() for value in (by, implementer, note)):
        raise WorkflowError("record the reviewer, implementer and basis for unchanged assertions")
    if by.strip().casefold() == implementer.strip().casefold():
        raise WorkflowError("the reviewer and implementer must be different")
    rechecks = state.setdefault("scenario_rechecks", {})
    rechecks.pop(args.scenario, None)
    run.save(state)
    record = run_command(repo, run, command, args.timeout, target=candidate)
    if record["exit_code"]:
        raise WorkflowError(f"scenario revalidation returned exit code {record['exit_code']}")
    if environment_key(repo, [command]) != environment:
        raise WorkflowError("the execution environment changed during revalidation")
    rechecks[args.scenario] = {
        **record, "history_hash": history_hash, "receipt": run.save_receipt("recheck", raw),
    }
    run.save(state)


def record_characterization(repo, run, state, args, command):
    existing = state.get("existing_scenarios", [])
    if args.scenario not in existing:
        raise WorkflowError("declare existing behavior when starting the change")
    candidate = repo.snapshot()
    requirements = requirements_hash(state)
    by, note = args.by, args.note
    raw = None
    if args.approval:
        if by is not None or note is not None:
            raise WorkflowError("use either a scoped approval or the manual approval arguments")
        problems = decision_problems(state)
        if problems:
            raise WorkflowError("\n".join(problems))
        raw = args.approval.read_bytes()
        data = json.loads(raw, object_pairs_hook=unique_fields)
        if (not isinstance(data, dict) or data.get("base") != state["base"]
                or data.get("candidate") != candidate or data.get("requirements_hash") != requirements):
            raise WorkflowError("approval must match the base, candidate and current requirements")
        approved = data.get("scenarios")
        if (not isinstance(approved, dict) or args.scenario not in approved
                or set(approved) - set(existing)
                or not all(isinstance(value, str) and value.strip() for value in approved.values())):
            raise WorkflowError("approve only declared existing scenarios and give each a reason")
        by, note = data.get("by"), approved[args.scenario]
    elif state.get("characterization_approval_required"):
        raise WorkflowError("this change requires a scoped characterization approval")
    if not all(isinstance(value, str) and value.strip() for value in (by, note)):
        raise WorkflowError("record who approved the existing behavior and why")
    if state.get("characterization_approval_required"):
        problems = check_problems(repo, run, state, candidate)
        if problems:
            raise WorkflowError("\n".join(problems))
    checks = state.setdefault("forward_checks", {})
    checks.pop(args.scenario, None)
    run.save(state)
    record = run_command(repo, run, command, args.timeout, target=candidate)
    if record["exit_code"] != 0:
        raise WorkflowError(f"forward test returned exit code {record['exit_code']}")
    record.update(base=state["base"], by=by, note=note, requirements_hash=requirements)
    if raw is not None:
        record["approval"] = run.save_receipt("characterization", raw)
    checks[args.scenario] = record
    run.save(state)


def record_check(repo, run, state, args, command):
    if args.gate in policy_gates(state):
        raise WorkflowError(f"check {args.gate} is configured; use sunai verify for this gate")
    names = list(dict.fromkeys(args.require_go_test))
    if names:
        validate_go_command(command)
    if args.gate in state["checks"]:
        del state["checks"][args.gate]
        run.save(state)
    record = run_command(repo, run, command, args.timeout)
    if record["exit_code"]:
        raise WorkflowError(f"{args.gate} check returned exit code {record['exit_code']}")
    if names:
        named_go_passes(run.directory / record["log"], names)
        record["go_tests"] = names
    state["checks"][args.gate] = record
    run.save(state)


def record_review(repo, run, state, args):
    receipt = None
    if args.report:
        if any(value is not None for value in (args.candidate, args.by, args.note)):
            raise WorkflowError("use either a review report or the manual review arguments")
        receipt = args.report.read_bytes()
        payload = json.loads(receipt)
        if not isinstance(payload, dict):
            raise WorkflowError("a review receipt must be a JSON object")
        candidate, by, note = (payload.get(key) for key in ("candidate", "by", "note"))
    else:
        if state.get("review_receipt_required"):
            raise WorkflowError("this change requires a structured review receipt")
        candidate, by, note = args.candidate, args.by, args.note
    if not isinstance(candidate, str) or candidate != repo.snapshot():
        raise WorkflowError("candidate changed; review the current candidate before recording approval")
    if not all(isinstance(value, str) and value.strip() for value in (by, note)):
        raise WorkflowError("provide the reviewer and a review note")
    if receipt is not None and (payload.get("decision") != "pass" or payload.get("blocking") != []):
        state["review"] = None
        run.save(state)
        raise WorkflowError("a review receipt must pass without blocking findings")
    record = {"candidate": candidate, "by": by, "note": note}
    if state.get("storage_contract"):
        evidence = storage_evidence(repo, state, candidate)
        if not evidence or payload.get("storage_evidence") != evidence:
            raise WorkflowError("review receipt must name the current verified storage evidence")
        record["storage_evidence"] = evidence
    if receipt is not None:
        record["receipt"] = run.save_receipt("review", receipt)
    state["review"] = record
    run.save(state)


def record_knowledge(repo, run, state, args):
    if args.note is not None and not args.note.strip():
        raise WorkflowError("provide a knowledge note or use --none")
    state["knowledge"] = {"candidate": repo.snapshot(), "note": args.note}
    run.save(state)


def intact_log(run, record):
    path = run.directory / record["log"]
    return path.is_file() and digest_file(path) == record["log_hash"]


def policy_gates(state):
    return state.get("policy", {}).get("gates", {})


def check_matches(repo, run, record, candidate, policy=None):
    if not record or record["candidate"] != candidate:
        return False
    if policy is None:
        return record["exit_code"] == 0 and intact_log(run, record)
    steps = record.get("steps", [])
    if [step["command"] for step in steps] != policy["commands"] or any(
        step["candidate"] != candidate or step["exit_code"] != 0
        or not intact_log(run, step) for step in steps
    ):
        return False
    if "receipt" in policy:
        try:
            return record.get("receipt_hash") == receipt_digest(repo, policy["receipt"])
        except (OSError, WorkflowError):
            return False
    return True


def check_problems(repo, run, state, candidate):
    policies = policy_gates(state)
    return [f"check {gate}: run on the current candidate" for gate in state["gates"]
            if not check_matches(repo, run, state["checks"].get(gate), candidate, policies.get(gate))]


def verify_policy(repo, run, state, args):
    configured = policy_gates(state)
    if not configured:
        raise WorkflowError("no project check policy was frozen for this change")
    gates = list(dict.fromkeys(args.gate or [gate for gate in state["gates"] if gate in configured]))
    unknown = set(gates) - configured.keys()
    if unknown:
        raise WorkflowError("gates not configured: " + ", ".join(sorted(unknown)))
    entries = repo.working_entries()
    if state.get("scope"):
        require_scope(repo, state, entries)
    candidate = fingerprint(entries)
    for gate in gates:
        policy = configured[gate]
        commands = policy["commands"]
        old = state["checks"].get(gate)
        try:
            environment = environment_key(repo, commands)
        except (WorkflowError, OSError):
            state["checks"].pop(gate, None)
            run.save(state)
            raise
        if (args.reuse and check_matches(repo, run, old, candidate, policy)
                and old.get("environment") == environment):
            print(f"{gate}: reused verified evidence")
            continue
        state["checks"].pop(gate, None)
        run.save(state)
        steps = []
        for command in commands:
            record = run_command(repo, run, command, policy["timeout"], target=candidate)
            if record["exit_code"]:
                raise WorkflowError(f"{gate} check returned exit code {record['exit_code']}")
            steps.append(record)
        record = {"candidate": candidate, "steps": steps, "environment": environment}
        if "receipt" in policy:
            record["receipt_hash"] = receipt_digest(repo, policy["receipt"])
        state["checks"][gate] = record
        run.save(state)
        print(f"{gate}: passed ({len(steps)} command(s))")


def frozen_input_problems(repo, state):
    inputs = [("spec", state["spec"], state["spec_hash"])]
    inputs.extend(("artifact", path, expected)
                  for path, expected in state.get("artifacts", {}).items())
    if state.get("policy"):
        inputs.append(("policy", state["policy"]["path"], state["policy"]["hash"]))
    problems = []
    for kind, path, expected in inputs:
        try:
            if repo.specification(path) == expected:
                continue
        except WorkflowError:
            pass
        problems.append(f"{kind} changed or missing: {path}; approve the revision before restarting")
    return problems


def scope_problems(outside):
    return [f"path outside approved scope: {path}" for path in outside]


def require_scope(repo, state, entries):
    problems = scope_problems(scope_report(repo, state, entries)["outside"])
    if problems:
        raise WorkflowError("\n".join(problems))


def report(repo, run, state, commit=None):
    entries = repo.working_entries()
    candidate = fingerprint(entries)
    pending = frozen_input_problems(repo, state)
    design_changed = bool(pending)
    pending.extend(decision_problems(state))
    if state.get("scope"):
        pending.extend(scope_problems(scope_report(repo, state, entries)["outside"]))
    for item in scenario_queue(state, candidate, lambda record: intact_log(run, record)):
        scenario = item["scenario"]
        if item["next"] == "reset":
            pending.append(f"scenario {scenario}: evidence missing or changed; reset the scenario")
        elif item["next"] == "refactor" and len(item["recorded"]) == len(STEPS):
            pending.append(f"scenario {scenario}: rerun refactor on the current candidate")
        elif item["next"] is not None:
            pending.append(f"scenario {scenario}: run {item['next']}")
    pending.extend(check_problems(repo, run, state, candidate))
    storage = state.get("storage_contract")
    evidence = storage_evidence(repo, state, candidate) if storage and not design_changed else None
    if storage and not evidence:
        pending.append("check storage: validate the current write sample")
    review = state["review"]
    if not review or review["candidate"] != candidate:
        pending.append("review: record approval of the current candidate")
    elif review.get("receipt") and not intact_log(run, review["receipt"]):
        pending.append("review: archived receipt is missing or changed")
    elif state.get("review_receipt_required") and not review.get("receipt"):
        pending.append("review: record a passing structured review receipt")
    elif storage and (not evidence or review.get("storage_evidence") != evidence):
        pending.append("review: review the current storage evidence")
    knowledge = state.get("knowledge")
    if state.get("knowledge_required") and (not knowledge or knowledge["candidate"] != candidate):
        pending.append("knowledge: record a decision for the current candidate")
    if commit and repo.committed_snapshot(commit) != candidate:
        pending.append("commit does not contain the exact audited working tree files")
    result = {"complete": not pending, "candidate": candidate, "pending": pending,
              "requirements_hash": requirements_hash(state),
              "stage": current_stage(state, pending, design_changed), **state}
    if storage:
        result["storage_evidence"] = evidence
    if commit:
        result["commit"] = commit
    return result


def guard_branch_pushes(repo, run, state, entries):
    tips = set()
    for line in entries:
        fields = line.split()
        if len(fields) != 4:
            raise WorkflowError("invalid pre-push input from Git")
        _, oid, remote_ref, _ = fields
        if remote_ref.startswith("refs/heads/"):
            if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", oid):
                raise WorkflowError("invalid branch object ID in pre-push input")
            if any(char != "0" for char in oid):
                tips.add(oid)
    for tip in sorted(tips):
        repo.git("merge-base", "--is-ancestor", state["base"], tip)
        result = report(repo, run, state, tip)
        if not result["complete"]:
            raise WorkflowError(f"push blocked for {tip}:\n" + "\n".join(result["pending"]))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    options, separator, command = argv, False, []
    if "--" in argv:
        index = argv.index("--")
        options, separator, command = argv[:index], True, argv[index + 1:]
    parser = parser_for_cli()
    args = parser.parse_args(options)
    needs_command = args.task in ("check", "tdd", "characterize")
    if needs_command and not command:
        parser.error("pass a command after --")
    if not needs_command and separator:
        parser.error("only check, tdd and characterize accept a command after --")
    if args.task == "audit" and (args.delivery or args.acceptance) and not args.commit:
        parser.error("delivery and acceptance audits require --commit")
    if args.task == "classify":
        print(json.dumps(classify(args)))
        return 0

    try:
        if args.task == "demo":
            return run_demo()
        if args.task == "init":
            install(git_root(args.path.expanduser().resolve()))
            return 0
        repo = Repository()
        if args.task == "context":
            print(json.dumps(load_context(repo, args.phase, args.show), indent=2))
            return 0
        if args.task == "lookup":
            print(json.dumps(lookup(repo, args.index, args.kind, args.terms)))
            return 0
        if args.task == "merge-check":
            result = merge_preview(repo, args.source, args.target)
            print(json.dumps(result, indent=2))
            return int(not result["clean"])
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
            if args.task == "guard-edit":
                paths = [normalize_scope(path) for path in args.paths]
                if any(path.endswith("/") for path in paths):
                    raise WorkflowError("guard-edit requires exact file paths")
                if any((repo.root / path).resolve() != repo.root / path for path in paths):
                    raise WorkflowError("guard-edit cannot verify edits through symbolic links")
                problems = frozen_input_problems(repo, state) + decision_problems(state)
                problems.extend(scope_problems(outside_scope(paths, state.get("scope", []))))
                if problems:
                    raise WorkflowError("\n".join(problems))
                return 0
            if args.task == "history":
                entries = []
                for path in sorted((run.directory / "history").glob("*.json")):
                    archived = json.loads(path.read_text(encoding="utf-8"))
                    entries.append({key: archived[key] for key in ("action", "created", "reason")}
                                   | {"file": str(path)})
                print(json.dumps(sorted(entries, key=lambda item: item["created"]), indent=2))
                return 0
            if args.task == "metrics":
                print(json.dumps(metrics(state), indent=2))
                return 0
            if args.task == "scenario-plan":
                print(json.dumps(scenario_queue(state, repo.snapshot(),
                                               lambda record: intact_log(run, record)), indent=2))
                return 0
            if args.task == "scope":
                scope = scope_report(repo, state, repo.working_entries())
                print(json.dumps(scope, indent=2))
                return int(bool(scope["outside"]))
            if args.task == "pre-commit":
                repo.git("diff", "--cached", "--check")
                if state.get("scope"):
                    staged = repo.git("write-tree").decode().strip()
                    require_scope(repo, state, repo.tree_entries(staged))
                return 0
            if args.task == "pre-push":
                guard_branch_pushes(repo, run, state, sys.stdin)
                return 0
            if args.task in ("status", "audit", "plan", "render", "delivery", "acceptance"):
                ref = getattr(args, "commit", None)
                result = report(repo, run, state, repo.commit(ref) if ref else None)
                if args.task == "delivery":
                    problems = record_ci_receipt(run, state, result, args.report)
                    print(json.dumps({"complete": not problems, "commit": result["commit"],
                                      "pending": problems}, indent=2))
                    return int(bool(problems))
                if args.task == "acceptance":
                    record_acceptance(run, state, result, args.report)
                    problems = acceptance_problems(state, result, lambda item: intact_log(run, item))
                    print(json.dumps({"complete": not problems, "commit": result["commit"],
                                      "pending": problems}, indent=2))
                    return int(bool(problems))
                if args.task == "render":
                    content = render(args.change, result)
                    if args.format == "html":
                        content = ("<!doctype html><meta charset=\"utf-8\">"
                                   "<title>SunAI handoff</title><pre>" + escape(content) + "</pre>")
                    print(content)
                    return 0
                if args.task == "audit" and args.delivery:
                    result["pending"].extend(ci_problems(state, result["candidate"], result["commit"]))
                if args.task == "audit" and (args.acceptance or (args.delivery and state.get("required_acceptance"))):
                    result["pending"].extend(acceptance_problems(
                        state, result, lambda item: intact_log(run, item)))
                result["complete"] = not result["pending"]
                if args.task == "plan":
                    result = {key: result[key] for key in ("mode", "base", "spec", "gates",
                                                           "candidate", "pending", "complete", "stage")}
                    result["configured_gates"] = list(policy_gates(state))
                    result["scenario_ids"] = list(state["scenarios"])
                    if "required_acceptance" in state:
                        result["required_acceptance"] = state["required_acceptance"]
                print(json.dumps(result, indent=2))
                return int(args.task == "audit" and not result["complete"])
            problems = frozen_input_problems(repo, state)
            if problems:
                raise WorkflowError("\n".join(problems))
            if args.task == "tdd":
                record_scenario(repo, run, state, args, command)
            elif args.task == "scenario-revalidate":
                revalidate_scenario(repo, run, state, args)
            elif args.task == "characterize":
                record_characterization(repo, run, state, args, command)
            elif args.task == "check":
                record_check(repo, run, state, args, command)
            elif args.task == "verify":
                verify_policy(repo, run, state, args)
            elif args.task == "storage-check":
                record_storage(repo, run, state, args.sample)
            elif args.task == "knowledge":
                record_knowledge(repo, run, state, args)
            elif args.task == "decision":
                record_decision(run, state, args)
            elif args.task == "scenario-reset":
                reset_scenario(run, state, args.scenario, args.reason)
            else:
                record_review(repo, run, state, args)
    except KeyboardInterrupt:
        print("sunai: interrupted", file=sys.stderr)
        return 130
    except (WorkflowError, OSError, ValueError, re.error) as error:
        print(f"sunai: {error}", file=sys.stderr)
        return 2
    return 0
