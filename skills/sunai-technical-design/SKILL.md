---
name: sunai-technical-design
description: Define and freeze a SunAI full change's cross-module behavior and contracts before dispatching module work.
---

# Technical Design

## Cross-module design

- Verify approved requirements and the current architecture. Draft the proposal
  and design with responsibilities, dependency direction, API and event
  contracts, error behavior, data ownership, consistency, migrations, and
  rollout or rollback where applicable.
- Include the important alternatives and why the proposed direction fits.
  Define acceptance and validation at the entry point visible to consumers.
- Keep module internals in module designs. Document unresolved cross-module
  decisions with the tradeoff and impacted owners, then ask in one batch.
- Complete a design review and resolve blocking findings before freezing the
  accepted revision. Record the controlling documents and version for dispatch.
- For changed decisions, revisit the controlling design and impacted module
  work before implementation resumes.
