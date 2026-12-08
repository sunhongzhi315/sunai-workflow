---
name: sunai-requirements-review
description: Review unclear or disputed requirements before SunAI designs a change. Identify evidence, missing decisions and acceptance scenarios.
---

# Requirements Review

## Review the request

1. Read the issue, supplied examples or attachments, existing contract, and the
   affected entry points. Identify any source material you cannot verify.
2. Check goal and scope, behavior and error cases, dependencies, compatibility,
   permissions or side effects, and observable acceptance criteria.
3. For a requirement that cites existing behavior, describe the baseline,
   then list each requested difference. Compare outcomes at the caller boundary.
4. Collect the decisions that would change the design or tests. Present them as
   one batch with the affected scenarios and evidence. Reuse confirmed decisions.
5. Hand off a short result with accepted criteria, unresolved blockers and
   a recommended workflow mode. Keep design work in the chosen design stage.
