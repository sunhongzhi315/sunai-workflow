---
name: sunai-source-analysis
description: Select the right evidence for questions about current behavior, symbols, configuration, schemas, documentation, or change impact.
---

# Source Analysis

## Pick a lookup for each fact

| Question | Where to look |
| --- | --- |
| What calls a known symbol, or what changes if I edit it? | Use the configured structural index or language server. Read the relevant source for implementation details. |
| Where is a known setting, log message, or command documented? | Search for the literal in relevant files and read it in context. |
| Which files explain unfamiliar behavior, configuration, or tables? | Use an existing source index to find candidate files. Verify each candidate against the current worktree. |

Split mixed questions. For example, locate the configuration file, read the
setting, then use structural lookup to identify its readers. Reproduce the
behavior separately when the question requires runtime evidence.

If the project already exports a source index, `sunai lookup --help` shows a
read-only way to rank candidate paths. When an index is unavailable or returns
no relevant suggestion, use a scoped text search for files or values and
targeted source reading for code. State which relationships still need checking.
Keep index generation and required architecture review in the project's
separate workflow.

## Evidence to gather

- Fix the worktree or committed ref and identify the relevant instructions.
  Read requirements, configuration values and logs from their owning sources.
- Follow the structural evidence from entry point to caller, implementation,
  dependency and observable result. Use the repository's code index, language
  server or CodeGraph when available. Check freshness and scope before relying
  on an index. Quote paths and symbols or reproducible commands for findings.
- Use targeted source inspection when a graph is unavailable. Identify what
  still needs confirmation. Separate code facts, inferences and runtime evidence.
- For an architecture change, examine modules, dependency edges and shared
  contracts across the affected architecture. Keep the map tied to the source
  ref and record what it covers. For an ordinary change, inspect relevant paths.
- Check alternative entry points, producers and consumers before a claim of
  absence. Record where you looked and what evidence would change the result.
