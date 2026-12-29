from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import tempfile

from .repository import WorkflowError

STEPS = ("red", "green", "refactor")


def archive(run, state, reason, action):
    """Keep the superseded state in the same private run directory as its logs."""
    folder = run.directory / "history"
    folder.mkdir(mode=0o700, exist_ok=True)
    record = {
        "created": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "reason": reason,
        "state": state,
    }
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False,
                                     dir=folder, prefix=f"{action}-", suffix=".tmp") as file:
        path = Path(file.name)
        try:
            json.dump(record, file, indent=2)
            file.write("\n")
            file.flush()
            path.replace(path.with_suffix(".json"))
        finally:
            path.unlink(missing_ok=True)


def record_decision(run, state, args):
    decisions = state.setdefault("decisions", {})
    prior = decisions.get(args.decision)
    if args.question is not None:
        if not args.question.strip():
            raise WorkflowError("provide a nonempty decision question")
        if prior:
            raise WorkflowError("decision already exists; use --answer or choose a new ID")
        decisions[args.decision] = {"question": args.question, "answer": None}
    else:
        if not prior:
            raise WorkflowError("record the decision question before answering")
        if not args.answer.strip():
            raise WorkflowError("provide a nonempty decision answer")
        if prior["answer"] == args.answer:
            return
        archive(run, state, f"revision to decision {args.decision}", "decision")
        prior["answer"] = args.answer
    state["review"] = None
    state.pop("delivery", None)
    state.pop("acceptance", None)
    state.pop("scenario_rechecks", None)
    forward = state.get("forward_checks", {})
    for name, proof in list(forward.items()):
        if "requirements_hash" not in proof:
            del forward[name]
    run.save(state)


def reset_scenario(run, state, scenario, reason):
    if not reason.strip():
        raise WorkflowError("provide the reason for resetting the scenario")
    history = state["scenarios"].get(scenario)
    forward = state.get("forward_checks", {})
    if history is None:
        raise WorkflowError(f"scenario was not declared: {scenario}")
    if not history and scenario not in forward:
        raise WorkflowError("scenario does not have evidence to reset")
    archive(run, state, reason, "scenario")
    state["scenarios"][scenario] = []
    forward.pop(scenario, None)
    state.get("scenario_rechecks", {}).pop(scenario, None)
    state["review"] = None
    state.pop("delivery", None)
    state.pop("acceptance", None)
    run.save(state)


def decision_problems(state):
    return [f"decision {name}: record the resolved answer"
            for name, item in state.get("decisions", {}).items() if item["answer"] is None]


def evidence_hash(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def requirements_hash(state):
    return evidence_hash({
        "spec": state["spec"], "spec_hash": state["spec_hash"],
        "artifacts": state.get("artifacts", {}), "decisions": state.get("decisions", {}),
    })


def scenario_history_hash(state, history):
    return evidence_hash([requirements_hash(state), history])


def scenario_queue(state, candidate, log_intact):
    rows = []
    requirements = requirements_hash(state)
    approval_required = state.get("characterization_approval_required")
    for name, history in state["scenarios"].items():
        if name in state.get("existing_scenarios", []):
            proof = state.get("forward_checks", {}).get(name)
            approval = proof.get("approval") if proof else None
            recorded_requirements = proof.get("requirements_hash") if proof else None
            if recorded_requirements is None and not approval_required:
                recorded_requirements = requirements
            valid = (proof and proof["candidate"] == candidate and proof["exit_code"] == 0
                     and proof["base"] == state["base"] and log_intact(proof)
                     and recorded_requirements == requirements
                     and (log_intact(approval) if approval else not approval_required))
            rows.append({"scenario": name, "recorded": ["forward"] if proof else [],
                         "next": None if valid else "characterize"})
            continue
        row = {"scenario": name, "recorded": list(STEPS[:len(history)])}
        if any(not log_intact(record) for record in history):
            next_step = "reset"
        elif len(history) < len(STEPS):
            next_step = STEPS[len(history)]
        elif history[-1]["candidate"] != candidate:
            history_hash = scenario_history_hash(state, history)
            proof = state.get("scenario_rechecks", {}).get(name)
            if (proof and proof["candidate"] == candidate and proof["exit_code"] == 0
                    and proof["history_hash"] == history_hash and log_intact(proof)
                    and log_intact(proof["receipt"])):
                next_step = None
            else:
                next_step = "refactor"
                row["history_hash"] = history_hash
        else:
            next_step = None
        rows.append({**row, "next": next_step})
    return rows


def current_stage(state, pending, design_changed=False):
    if decision_problems(state):
        return "requirements"
    if design_changed:
        return "design"
    if any(item.startswith(("scenario ", "check ", "path outside ")) for item in pending):
        return "implement"
    if any(item.startswith("review:") for item in pending):
        return "review"
    if pending:
        return "local-complete"
    return "delivery"


def metrics(state):
    scenarios = [step for sequence in state["scenarios"].values() for step in sequence]
    checks = [step for item in state["checks"].values() for step in item.get("steps", [item])]
    forward = list(state.get("forward_checks", {}).values())
    rechecks = list(state.get("scenario_rechecks", {}).values())
    return {
        "scenarios": len(state["scenarios"]),
        "scenario_steps": len(scenarios),
        "scenario_rechecks": len(rechecks),
        "check_commands": len(checks),
        "forward_checks": len(forward),
        "recorded_command_seconds": round(sum(step["seconds"] for step in scenarios + checks + forward + rechecks), 3),
        "decisions": len(state.get("decisions", {})),
    }


def render(change, report):
    """Render a compact handoff from the current audit, without raw command logs."""
    lines = [
        f"# SunAI handoff for {change}", "",
        f"- Mode `{report['mode']}`",
        f"- Stage `{report['stage']}`",
        f"- Candidate `{report['candidate']}`",
        f"- Base commit `{report['base']}`",
        f"- Local audit {'passed' if report['complete'] else 'pending'}",
    ]
    if report.get("commit"):
        lines.append(f"- Checked commit `{report['commit']}`")
    totals = metrics(report)
    lines.extend(["", "## Recorded evidence", "",
                  f"- Scenario steps {totals['scenario_steps']}",
                  f"- Check commands {totals['check_commands']}",
                  f"- Command time {totals['recorded_command_seconds']} seconds"])
    if totals["scenario_rechecks"]:
        lines.append(f"- Scenario revalidations {totals['scenario_rechecks']}")
    if report["pending"]:
        lines.extend(["", "## Pending", ""])
        for item in report["pending"]:
            lines.append("- " + " ".join(item.splitlines()))
    return "\n".join(lines)
