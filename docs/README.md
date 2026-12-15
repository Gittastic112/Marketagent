# Documentation

## Start with the task

| I want to… | Open first | Follow with |
|---|---|---|
| Research a company | [Step-by-step app guide](user-guide.md#from-an-idea-to-a-decision) | [Research questions](research/README.md) · [Memo template and example](research/decision-memo.md) |
| Understand what is installed | [Current state](current-state.md#dated-validation) | [Feature register](roadmaps/feature-register.md) · [Known gaps](limitations.md#investment-case-gaps) |
| Understand the case workflow | [Product brief](product-brief.md#proposed-investment-case) | [Section evidence](case-validation.md) · [S10–S17 gates](roadmaps/product-roadmap.md#immediate-delivery-order) · [Delivery tasks](roadmaps/delivery.md#investment-case-work) |
| Resume work with Codex | [Repository rules](../AGENTS.md#start-here) · [Handoff](HANDOFF.md#next-work) | [Domain owners](code-map.md#route-a-domain-change) or [investment case starting points](code-map.md#investment-case-starting-points) |
| Check a decision or release claim | [Scope and authority](roadmaps/review-decisions.md#current-scope) | [M01–M10 demo acceptance](roadmaps/completion-tracker.md#milestone-board) · [S1–S9 laptop checks](current-state.md#laptop-follow-up) |
| Assign a parallel batch | [Coordination guide](workstreams/README.md#parallel-local-implementation) | Use the agreed packet and ownership table for that batch only. |

## Product and research

- [Research folder](research/README.md) contains the analyst checklist and private memo template. The [glossary](glossary.md#research-decisions) distinguishes review tasks from personal decisions.
- [Data sources](data-sources.md) covers acquisition and provenance. The [adapter guide](adapters/README.md) covers configured inputs, operations and Research Lab.
- [Financial automation](roadmaps/financial-automation.md) explains what to automate, which decisions still require evidence, and how to qualify forecasting or ML on later filings.
- [Valuation and assumption methods](reference/valuation.md) covers calculations, benchmark priors and source selection. [Event scoring](reference/scoring.md) explains how the app ranks events for review.

## Setup, code and operations

| Need | Owner |
|---|---|
| Fresh install, sign-in or local configuration | [Local development](local-development.md) |
| Operate a running installation, run providers or recover data | [Operations](operations.md) |
| Find a maintenance script or data task | [Repository commands](../scripts/README.md) · [Backend commands](../backend/scripts/README.md) · [Compose roles](../docker/README.md) |
| Choose a test environment, build or verify a release | [Execution runbook](execution-runbook.md) |
| Understand runtime boundaries, data flow or permissions | [Architecture](architecture.md) · [Workflow implementation](reference/workflows.md) · [Security](security.md) |
| Look up a screen, HTTP endpoint or database table | [Frontend routes](route-inventory.md) · [Backend API](reference/api-map.md) · [Database schema](database-schema.md) |
| Work on presentation, themes or navigation | [UI guide](geist-ui.md) · [Style ownership](../frontend/styles/README.md) |

## Planning and maintenance

The [planning index](roadmaps/README.md) separates future work, installed scope, accepted milestones, financial policy and recorded decisions. Use the [workflow library](skills/README.md) for a particular kind of change. The [documentation rules](AGENTS.md) cover ownership, archiving and validation.

Historical handoffs, plans and checks live in the [archive](archive/README.md). Earlier workers’ original evidence has a separate [receipt index](workstreams/evidence/README.md).
