# Repository maintenance, December 14, 2026

Source baseline `c44b8e3` on `codex/research-improvements`. This was a working-tree change. The personal app, database, private settings, stored evidence, recovery sets and schedules remained outside the change.

## Disposition

| Area | Change and verification |
|---|---|
| Backend | Removed `backend/app/services/decision_readiness_engine.py` (3,632 bytes) and `backend/app/services/opportunity_cost_engine.py` (3,602 bytes). Both matched the baseline. No runtime importer, API caller or test caller was found. The [active benchmark calculation](../../../../backend/app/services/portfolio_benchmark.py), decision journal, registered models and migration history remain. Historical image manifests keep their original inputs. |
| Frontend | Relocated 59 `frontend/lib/*.test.ts` files to [tests](../../../../frontend/tests/), `lib/fixtures/server-action-exports.json` to [tests/fixtures](../../../../frontend/tests/fixtures/) and `lib/test-support/read-styles.ts` to [tests/support](../../../../frontend/tests/support/). The files match the original after reversing import and file lookup edits. The package runner and current workstream paths moved together. |
| Documentation | The [roadmap](../../../roadmaps/product-roadmap.md) owns section gates. The [work items](../../../roadmaps/delivery.md) match all 45 planning IDs and titles. The archive preserves [prior designs](../../plans/README.md), [review packets](../../README.md), [release checks](research-releases-through-2026-12-13.md) and [old activation procedures](local-upgrade-commands-2026-12-13.md). |
| Retention | Retained all six Compose roles, dated review receipts, original corpus files and separate runtime workbooks. A matching content hash alone cannot establish that either role is redundant. No recovery material or private research was pruned. |

The two service removals account for 7,234 source bytes. The active handoff and current-state pair went from 39,944 to 10,775 bytes. Their older evidence is still available in the archive. These measurements describe code and reading scope. They do not measure filesystem space reclaimed.

## Validation

- Isolated backend, including a disposable PostgreSQL instance and six read-only public originals. 2,747 passed with two passing subtests and no skips. The 569 warnings include dependency deprecations and SQLAlchemy session warnings in the saved-valuation concurrency tests.
- Frontend in an isolated Node 24 environment. All 452 tests passed before and after relocation. TypeScript, generated adapter contract comparison and the production build passed.
- Repository tooling. 113 tests passed across documentation, CI scope, recovery, dependency, Compose and other project tools. The separate ownership suite passed ten cases. The two new guard tests first reproduced unreported task and test-path errors.
- No UI behavior changed. No browser or live-provider qualification was claimed. The [installed observation](../../../current-state.md#dated-validation) and the [verification runbook](../../../execution-runbook.md#choose-the-right-environment) retain their separate roles.
