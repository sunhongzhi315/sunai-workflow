# Project workflow

Use the `sunai-workflow` skill for requirement analysis, development and resumed
changes. Apply the closest instructions for each affected path.

- Read `.sunai/rules/core.md` first. Use the coding, testing, security, design
  conformance, review and Git rules that apply to the current step.
- Use `.sunai/templates/change/` to start the documents required for a change.
  Keep the reviewed spec and design in Git and run records in SunAI's private
  worktree directory.
- Record actual scenario results, review and checks for the delivered candidate.
  Follow the repository's existing permissions for external GitHub actions.

## Repository checks

Record the format, lint, test and build commands the team uses. Document any
approved test environments and the checks that must pass before release.
