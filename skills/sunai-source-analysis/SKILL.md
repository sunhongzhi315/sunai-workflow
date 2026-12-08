---
name: sunai-source-analysis
description: Establish source and architecture evidence when the SunAI workflow needs current behavior, symbols, callers, or impact scope.
---

# Source Analysis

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
