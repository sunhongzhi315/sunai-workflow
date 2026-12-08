---
name: sunai-spec-workflow
description: Select one change-spec action for SunAI or a repository that already uses OpenSpec. Prepare or resume the correct artifacts.
---

# Spec Workflow

## Choose the action

| Intent | Action |
| --- | --- |
| Investigate | Explore the requirements and source scope read-only |
| Start or propose | Create or draft a proposal and the next required artifact |
| Continue or fast-forward | Preserve the current work and fill known missing artifacts in order |
| Implement | Hand the frozen spec and tasks to SunAI scenario TDD |
| Verify | Compare implementation and evidence with each scenario |
| Sync | Reconcile approved changes to the owning spec |
| Archive | Close a completed change for which archival is authorized |
| Onboard | Run the demonstration and identify the target repository's artifact layout |

Use the target repository's existing spec layout and validation commands. If it
uses OpenSpec, inspect the installed command and configuration, then validate
the affected change before handoff. Plain Markdown repositories can use the
bundle's change starters.

Keep proposal, design, spec and tasks in Git and runtime logs in SunAI's
private worktree directory. Only freeze stable inputs with `--artifact`.
Review each target individually for a bulk archive.
