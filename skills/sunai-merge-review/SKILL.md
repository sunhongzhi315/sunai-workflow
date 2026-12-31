---
name: sunai-merge-review
description: Assess merge readiness for fixed Git source and target commits when explicitly asked. Produce a read-only verdict.
---

# Merge Review

## Assess fixed refs

1. Resolve source and target as commits. Record the merge base or all plausible
   bases, approved design, reviewed source SHA and relevant PR receipt.
2. Compare source changes with target changes and identify conflicts, shared
   touched interfaces, and tests that need rerunning against the integration
   result. Prefer the hosting provider's mergeability for those exact refs
   or simulate in a disposable clone.
3. Confirm that policy checks and required CI match the candidate to merge.
   Attribute any blocker to a change in the source or to an explicit merge
   requirement. If both sides change the same persisted JSON, verify the
   approved write shape and affected readers against the integration result.
4. Return READY, BLOCKED or NEEDS EVIDENCE with refs, findings, conflicts and
   verification. The review ends at the verdict. A subsequent merge is a
   separate operation under the repository's authorization and branch policy.
