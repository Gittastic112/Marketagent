# Code map

Find the row for the feature, open its owning files, then follow the tests. For an exact page or router, use the [frontend route inventory](route-inventory.md) or [backend API map](reference/api-map.md).

## Route a domain change

| Work on | Jump to |
|---|---|
| Filings, PDF extraction, periods and dated financials | [Filings and financial evidence](#filings-and-financial-evidence) |
| Drafts, first-model confirmation, scenarios and peers | [Valuation and assumptions](#valuation-and-assumptions) |
| Today, briefs, price moves, pinned notes and thesis decisions | [Company research and stock charts](#company-research-and-stock-charts) |
| Holdings, dated returns, FX, performance and macro factors | [Portfolio and macro](#portfolio-and-macro) |
| External feeds, quote history, adapter contracts and lab runs | [Providers and Research Lab](#providers-and-research-lab) |
| Authentication, persistence, health, workers and CI | [Runtime and dependencies](#runtime-and-dependencies) · [Platform and data health](#platform-and-data-health) · [Verification](#safe-verification-entry-points) |

For a text lookup from the repository root, use the feature name.

~~~bash
rg -n -i '^\| company price history' docs/code-map.md
~~~

An assigned parallel batch also uses its [explicit write allocations](workstreams/README.md#parallel-local-implementation).

### Delivery starting points

The [proposed roadmap](roadmaps/product-roadmap.md#immediate-delivery-order) owns order and exit criteria. Start at these existing files, then trace the route, contract, callers and test fixtures. The linked tests are starting coverage. Add the missing regression cases for the specific task.

| Work | Services | Frontend | Tests |
|---|---|---|---|
| [S1 · Performance](roadmaps/delivery.md#s1-performance) | [Dated inputs](../backend/app/services/dated_financial_inputs.py) · [History](../backend/app/services/source_fact_history.py) · [financial_impact](../backend/app/services/financial_impact.py) | [Screen](../frontend/app/companies/[id]/fundamentals/page.tsx) · [Related UI](../frontend/app/companies/[id]/valuation/[model_id]/page.tsx) | [Boundaries](../backend/tests/test_dated_financial_inputs.py) · [History](../backend/tests/test_source_fact_history.py) · [Browser](../frontend/e2e/financial-review-recovery.spec.ts) · [Benchmark](../frontend/scripts/research-latency.mjs) |
| [S2 · Daily workflow](roadmaps/delivery.md#s2-daily-workflow) | [Queue](../backend/app/services/review_queue.py) · [Policy and activity](../backend/app/services/review_decisions.py) · [brief_focus](../backend/app/services/brief_focus.py) | [Screen](../frontend/app/page.tsx) · [Queue](../frontend/components/review-queue.tsx) · [Resume](../frontend/components/review-activity.tsx) | [Backend](../backend/tests/test_review_queue.py) · [Browser](../frontend/e2e/financial-review-recovery.spec.ts) · [Timing](../frontend/scripts/research-inbox.mjs) |
| [S3 · Evidence](roadmaps/delivery.md#s3-evidence) | [Identity](../backend/app/services/fact_comparison.py) · [Receipts](../backend/app/services/financial_receipts.py) · [Batch](../backend/app/services/financial_review_batch.py) | [Comparison](../frontend/components/financial-receipts.tsx) · [Review](../frontend/components/financial-candidate-review.tsx) | [Identity](../backend/tests/test_fact_comparison.py) · [Replay](../backend/tests/test_financial_review_batch.py) · [Browser](../frontend/e2e/financial-receipts.spec.ts) |
| [S4 · Models](roadmaps/delivery.md#s4-models) | [Filing](../backend/app/services/filing_balance_context.py) · [Calculations](../backend/app/services/input_bridges.py) · [Review](../backend/app/services/valuation_bridges.py) · [Versions](../backend/app/services/assumption_versions.py) | [Impact](../frontend/components/valuation/financial-impact.tsx) · [Input review](../frontend/components/valuation/input-review.tsx) | [Filing](../backend/tests/test_filing_balance_context.py) · [Calculations](../backend/tests/test_input_bridges.py) · [Versions](../backend/tests/test_valuation_preview.py) · [Replay](../backend/tests/review_probe.py) |
| [S5 · Monitoring](roadmaps/delivery.md#s5-monitoring) | [Monitor](../backend/app/services/earnings_monitor.py) · [Source worker](../backend/app/services/valuation_source_refresh.py) · [Claim tests](../backend/app/services/earnings_claims.py) | [Screen](../frontend/app/daily-brief/page.tsx) · [Monitor](../frontend/components/earnings-monitor.tsx) | [Backend](../backend/tests/test_earnings_monitor.py) · [Browser](../frontend/e2e/earnings.spec.ts) |
| [S6 · Portfolio](roadmaps/delivery.md#s6-portfolio) | [Session](../backend/app/services/portfolio_close.py) · [Replay](../backend/app/services/portfolio_replay.py) | [Close](../frontend/components/portfolio/session-close.tsx) | [Backend](../backend/tests/test_session_close.py) · [Browser](../frontend/e2e/session-close.spec.ts) |
| [S7 · Machine learning](roadmaps/delivery.md#s7-machine-learning) | [Ordering](../backend/app/services/brief_relevance.py) · [Evaluation](../backend/app/services/relevance_evaluation.py) · [Passages](../backend/app/services/evidence_passages.py) | [Feedback](../frontend/components/relevance.tsx) · [Search](../frontend/components/source-passage-search.tsx) | [Backend](../backend/tests/test_relevance.py) · [Browser](../frontend/e2e/brief-focus.spec.ts) · [Queries](../frontend/e2e/relevance-search.spec.ts) |
| [S8 · Operations](roadmaps/delivery.md#s8-operations) | [Release checks](../backend/app/services/release_status.py) · [Operator](../scripts/release_guard.py) · [Heartbeat](../backend/app/services/market_data/source_worker_status.py) | [Release panel](../frontend/components/data-health/release-panel.tsx) · [Client](../frontend/lib/api/release.ts) | [API](../backend/tests/test_release_status.py) · [Journal](../scripts/test_release_guard.py) · [Browser](../frontend/e2e/release.spec.ts) |
| [S9 · Experience](roadmaps/delivery.md#s9-experience) | [Workspace API](../backend/app/api/routers/workspace.py) · [Evidence](../backend/app/services/workspace_evidence.py) · [Notes](../backend/app/services/research_workspace.py) | [Laptop flow](../frontend/components/research/research-desk.tsx) · [Sources](../frontend/components/research/source-drawer.tsx) · [Client](../frontend/lib/api/workspace.ts) | [API](../backend/tests/test_workspace.py) · [Navigation](../frontend/tests/workspace.test.ts) · [Browser](../frontend/e2e/workspace.spec.ts) |

### Filings and financial evidence

| Work | Start here | Contract/client and verification |
|---|---|---|
| Financial review planning | [service](../backend/app/services/financial_review_plan.py), [schemas](../backend/app/schemas/financials.py), [fundamentals route](../backend/app/api/routers/fundamentals.py) | [panel](../frontend/components/financial-review-plan.tsx), fundamentals page, test_financial_review_plan and financial-review-recovery browser workflow; read-only evidence planning |
| Strict and conditional financial inputs | [exact-period source selection](../backend/app/services/dated_financial_inputs.py), [comparison](../backend/app/services/first_valuation.py), [company route](../backend/app/api/routers/company_research.py) | [Financials comparison](../frontend/components/financial-scenario-comparison.tsx), [scenario checks](../backend/tests/test_financial_scenario_comparison.py) |
| Dated financial evidence | [dated read service](../backend/app/services/dated_financial_inputs.py), [publication precision](../backend/app/schemas/publication.py), [period basis](../backend/app/services/financial_period_basis.py), [PDF duration context](../backend/app/services/financial_period_context.py), [panel](../frontend/components/dated-financial-inputs.tsx) | New York research days, date-only disclosures, filing dates, competing revisions and annual period guards |
| Financial review | [fundamentals router](../backend/app/api/routers/fundamentals.py), [extraction](../backend/app/services/financial_extraction.py), [normalization/provenance](../backend/app/services/accounting_normalization.py), [source revisions](../backend/app/services/source_fact_history.py), [pure calculations](../backend/app/services/financial_metric_derivations.py) | [API](../frontend/lib/api/financials.ts); test_financial_metric_derivations, test_normalization_provenance, test_source_fact_history, candidate-version/extraction tests and certification fixtures; PDF-promotion browser checks |
| SEC compatibility intake | [audited workflow](../backend/app/services/sec_xbrl_ingestion.py), [bounded extractor](../backend/app/services/sec_xbrl_extractor.py) | test_sec_ingestion_compatibility verifies both routes create review candidates, preserve existing metrics and audit safe failures; the old fetch import shares the same bounded transport |
| Scoped financial coverage | [read-only inventory](../backend/app/services/financial_coverage_inventory.py), [CLI](../backend/scripts/report_financial_coverage.py), [source checklist](../data/certification/scoped-source-checklist.json) | test_financial_coverage_inventory; six scalar queries, source/review gaps, no certification or writes |
| Filing intake | [manual storage](../backend/app/services/filing_manual.py), [audited discovery](../backend/app/services/filing_acquisition.py), [bounded input](../backend/app/providers/filings/base.py) | [Explicit discovery UI](../frontend/components/filing-discovery.tsx); test_manual_filing_integrity, test_filing_acquisition_workflow, integration/test_ingestion_postgres and manual-filing.spec.ts verify read/command separation, retry/review preservation, identity and audit |
| Official India manual guidance | [identity-bound source selection](../backend/app/services/manual_filing_sources.py), [dated checklist](../data/certification/scoped-source-checklist.json) | Read-only NSE symbol/ISIN matching; filing acquisition exposes source/date/document guidance, never approved financial values |
| PDF resource isolation | [parent job boundary](../backend/app/services/pdf_jobs.py), [single-use worker](../backend/app/workers/pdf_parse_worker.py) | Financial/private extraction and previews use bounded children; test_pdf_job_limits and PDF browser review cover rejection, cleanup and retained workflows |
| Extraction evaluation | [router](../backend/app/api/routers/evaluation.py), [executor](../backend/app/services/extraction_evaluation.py), [workspace](../frontend/components/evaluation-workspace.tsx) | [contracts](../backend/app/schemas/evaluation.py), [client](../frontend/lib/api/evaluation.ts), [execution tests](../backend/tests/test_evaluation_execution.py); owned reports, exact source hash, independent reviewed reference, no candidate promotion |

### Valuation and assumptions

| Work | Start here | Contract/client and verification |
|---|---|---|
| Valuation setup | [Draft service](../backend/app/services/valuation_setup_draft.py), [source binding](../backend/app/services/draft_source_proposal.py), [first-model preview and confirmation](../backend/app/services/first_valuation.py) | [First-model UI](../frontend/components/valuation/first-model-review.tsx), [API](../frontend/lib/api/first-valuation.ts), [receipt and concurrency tests](../backend/tests/test_first_valuation.py) |
| Draft review UI | [controller](../frontend/components/valuation/use-autofill-draft.ts), [view](../frontend/components/valuation/autofill-draft-view.tsx), [fields](../frontend/components/valuation/autofill-draft-fields.ts) | Company/draft-keyed state, review/version checks and provenance display; test_valuation_setup_drafts covers partial/review-only save preservation |
| Reviewed version preview/save | [version service](../backend/app/services/assumption_versions.py), [state-bound review/raw archive](../backend/app/services/valuation_review.py), [preview contracts](../backend/app/schemas/valuation_preview.py), [client](../frontend/lib/api/valuation-preview.ts), [history](../frontend/components/valuation/version-history.tsx) | Base ID/time, deterministic preview hash and existing decision-log retry receipt; test_valuation_preview, test_assumption_version_integrity and integration/test_ingestion_postgres cover no-write preview, concurrency, omission, conflicts and rollback |
| Saved DCF and scenarios | [valuation router](../backend/app/api/routers/valuations.py), [DCF](../backend/app/services/dcf.py), [scenarios](../backend/app/services/scenario_engine.py) | [inputs](../backend/app/schemas/valuation_inputs.py), [outputs](../backend/app/schemas/valuation_outputs.py), [saved responses](../backend/app/schemas/valuation.py), [frontend API](../frontend/lib/api/valuation.ts); test_dcf, test_scenario_integrity, test_implied_pricing_integrity, test_valuation_write_guards |
| Core DCF zero/default handling | [DCF](../backend/app/services/dcf.py), [diagnostics](../backend/app/services/diagnostics_engine.py) | [zero/default regressions](../backend/tests/test_dcf_zero_defaults.py) cover forecasts, terminal math, sensitivity centers/funding inputs, invalid-zero diagnostics and persisted results; adjacent engine defaults are separate |
| Assumption methodology | [Method service](../backend/app/services/assumption_methodology.py), [method API](../backend/app/api/routers/assumptions.py), [methodology guide](reference/valuation.md#assumption-methods) | Backend selection and provenance; no mounted standalone method-selector component. Draft review and saved-input editing use the valuation setup/workspace owners |
| Autofill responsibilities | [workflow](../backend/app/services/assumption_autofill_engine.py), [financial inputs](../backend/app/services/assumption_financial_inputs.py), [provenance](../backend/app/services/assumption_provenance.py) | Reviewed input lookup, deterministic provenance/readiness, draft orchestration |
| Source-to-valuation automation | [source adapters](../backend/app/services/valuation_source_inputs.py), [refresh queue](../backend/app/services/valuation_source_refresh.py), [worker](../backend/app/workers/valuation_source_scheduler.py) | [owned router](../backend/app/api/routers/valuation_refresh.py), [contracts](../backend/app/schemas/valuation_refresh.py), [browser client](../frontend/lib/api/valuation-refresh.ts), [panel](../frontend/components/valuation/source-refresh-panel.tsx); owner-scoped queued cancellation uses the worker lock; test_valuation_source_inputs, test_valuation_source_refresh, test_sec_xbrl_extractor and valuation-refresh.test.ts |
| US benchmark intake | [audited intake](../backend/app/services/damodaran_us_ingestion.py), [existing parsers](../backend/app/services/damodaran_ingestion.py), [CLI](../scripts/ingest_damodaran.py) | [coverage registry](../backend/app/services/damodaran_coverage.py), [source record](../damodaran_knowledge_base_v1/reference/us_benchmark_intake_2026.md); test_damodaran_us_ingestion and test_damodaran_coverage |
| Workbook parsing | [pure parser](../backend/app/services/damodaran_workbook.py), [ingestion](../backend/app/services/damodaran_ingestion.py) | Workbook reading/header/value checks separate from dataset persistence |
| Industry allocation UI | [mapping card](../frontend/components/valuation/industry-mapping-card.tsx) | [Pending-request browser checks](../frontend/e2e/valuation-loading.spec.ts); desktop/mobile loading contrast and recovery after the request completes |
| Peer/relative valuation | [router](../backend/app/api/routers/relative_valuation.py), [peer service](../backend/app/services/peer_valuation_sets.py), [relative engine](../backend/app/services/relative_valuation.py) | [API](../frontend/lib/api/relative-valuation.ts), [manager](../frontend/components/valuation/peer-set-manager.tsx); tests named peer, relative, saved_relative |
| Peer review UI | [controller](../frontend/components/valuation/use-peer-set.ts), [view](../frontend/components/valuation/peer-set-view.tsx), [fields](../frontend/components/valuation/peer-set-fields.ts) | Company-keyed state, late-response isolation, source-preserving form/CSV review |
| Peer calculation boundary | [contracts](../backend/app/schemas/peer_valuation.py), [diagnostics](../backend/app/services/peer_diagnostics.py), [persistence](../backend/app/services/peer_valuation_sets.py) | Pure inputs/calculation/receipt hashing separate from atomic owner-scoped mutations; legacy service imports stay compatible |
| Saved output UI | [workspace](../frontend/components/advanced-workspace.tsx), [cards](../frontend/components/valuation/saved-output-cards.tsx) | [trust/display helper](../frontend/lib/valuation-output-state.ts), scenario-display and implied-pricing helpers/tests |
| Saved projections and specialized forms | [projections](../frontend/components/valuation/saved-projections.tsx), [column mapping](../frontend/lib/valuation-projections.ts) | valuation-projections and scenario-display tests; bank equity labels, relative forecast years and model-specific validation |
| Supplementary equity estimates | [FCFE/DDM and payout service](../backend/app/services/fcfe_ddm_engine.py) | [integrity regressions](../backend/tests/test_fcfe_ddm_integrity.py); complete finite cash flows, explicit equity rate/growth/shares, zero preservation, method-specific availability and currency-aware payout diagnostics |
| Specialized valuation | [excess-return engine](../backend/app/services/financial_services_engine.py), [distressed engine](../backend/app/services/distressed_engine.py) | [specialized integrity tests](../backend/tests/test_specialized_valuation_integrity.py); explicit equity inputs, finite results, consistent bridge/gaps, model-specific scenarios and persisted diagnostics |
| Reverse DCF | [saved-basis service](../backend/app/services/reverse_dcf_service.py), [solver](../backend/app/services/reverse_dcf_engine.py), [panel](../frontend/components/valuation/reverse-dcf-panel.tsx) | test_reverse_dcf_integrity and reverse-dcf-state tests; bounded, non-writing solves from saved inputs |
| Real Options | [owned route](../backend/app/api/routers/real_options.py), [saved-basis service](../backend/app/services/saved_real_options.py), [panel](../frontend/components/valuation/real-options-panel.tsx) | [pure contracts](../backend/app/schemas/real_options.py), [client](../frontend/lib/api/real-options.ts), test_saved_real_options and real-options-state tests; total common-equity units, saved shares/currency, no writes |
| Valuation AI explanations | [saved basis](../backend/app/services/valuation_ai_basis.py), [AI route](../backend/app/api/routers/ai.py), [contracts](../backend/app/schemas/valuation_ai.py) | Exact assumption ID/time and output hash, diagnostics before memo generation, provenance and historical-read status; test_valuation_ai_basis and valuation-explanation browser checks |

### Company research and stock charts

| Work | Start here | Contract/client and verification |
|---|---|---|
| Company price history and thesis pins | [Timeline](../backend/app/services/price_timeline.py), [price decision](../backend/app/services/price_decision.py), [routes](../backend/app/api/routers/company_research.py), [model](../backend/app/models/thesis_note.py) | [Chart](../frontend/components/company-price-chart.tsx), [decision form](../frontend/components/price-pin-decision.tsx), [browser test](../frontend/e2e/price-timeline.spec.ts). Original close, source timing, assumption and owner-scoped valuation version. |
| Today and holdings review queue | [projection](../backend/app/services/review_queue.py), [contracts](../backend/app/schemas/review_queue.py), [panel](../frontend/components/review-queue.tsx), [client](../frontend/lib/api/review-queue.ts) | dashboard router, home and portfolio overview callers; test_review_queue covers ownership, stable identities, limits, holdings and SELECT-only query budget |
| Daily Brief | [router](../backend/app/api/routers/daily_brief.py), [engine](../backend/app/services/morning_briefing_engine.py), [public coverage](../backend/app/services/brief_public_coverage.py) | [contracts](../frontend/lib/api/daily-brief.ts), [coverage panel](../frontend/components/brief-public-coverage.tsx), [page](../frontend/app/daily-brief/page.tsx); public-coverage/dashboard/daily-brief tests cover bounded counts, historical unknowns, source parity and deterministic manual/scheduled assembly |
| Stored source library | [document router](../backend/app/api/routers/raw_documents.py), [contracts](../backend/app/schemas/document_library.py), [page](../frontend/app/documents/page.tsx) | test_document_library; bounded literal-title/company/type/candidate-review/publication filters and pagination. Document approval is not inferred from candidate status |
| Saved private brief context | [bounded snapshot](../backend/app/services/brief_private_context.py), [pure contract](../backend/app/schemas/brief_context.py), [panel](../frontend/components/brief-private-research.tsx) | test_brief_private_context; manual/scheduled owner-scoped as-generated evidence, exact IDs/hashes, separate reviewed and pending queues, no provider calls |
| Dated source passages and AI source-review evaluation | [passage routes](../backend/app/api/routers/search.py), [passage ranking](../backend/app/services/evidence_passages.py), [evaluation API](../backend/app/api/routers/evaluation.py) | [passage browser](../frontend/components/source-passage-search.tsx), [replay and history](../frontend/components/brief-evaluation-panel.tsx), [labeled retrieval comparison](../backend/scripts/evaluate_passage_retrieval.py) |
| Private research intake, retrieval and archiving | [router](../backend/app/api/routers/brief_sources.py), [workflow/search](../backend/app/services/brief_sources.py), [lifecycle](../backend/app/services/brief_source_lifecycle.py), [PDF extraction](../backend/app/services/brief_source_extraction.py) | [contracts](../backend/app/schemas/brief_sources.py), [intake](../frontend/components/brief-source-inbox.tsx), [library](../frontend/components/brief-source-library.tsx), [archive controls](../frontend/components/brief-source-lifecycle.tsx), [client](../frontend/lib/api/brief-sources.ts); test_brief_sources, test_brief_source_search, test_brief_source_lifecycle, brief-sources.test.ts and brief-source-search.spec.ts cover privacy, paging, lifecycle/scan conflicts, exact citations and review-only links |
| Company business context | [bounded read model](../backend/app/services/company_research.py), [cards](../frontend/components/company-research-cards.tsx) | [endpoint](../backend/app/api/routers/company_research.py); test_company_research checks one-query selection and excludes quarterly financial sections |
| Company coverage display | [stored quote](../frontend/components/company-market-header.tsx), [recorded financials](../frontend/components/financial-trends.tsx), [saved-model summary](../frontend/components/company-valuation-summary.tsx) | data-panels.test.ts, server-page-states.test.ts and company-coverage.spec.ts protect units, visible dates, canonical/legacy metric conflicts, zero/missing/error states, bounded notes and source links |
| Private-source comparison | [read-only service](../backend/app/services/brief_source_triage.py), [pure contracts](../backend/app/schemas/brief_triage.py), [workspace](../frontend/components/brief-source-triage.tsx) | [domain API](../frontend/lib/api/brief-triage.ts), test_brief_source_triage and brief-triage.test.ts; v2 quoted period/currency/scope labels, unknown/incompatible basis, exact-span receipts, bounded coverage, duplicate/Mock Data separation; no provider calls |
| Analyst comparison decisions | [review service](../backend/app/services/brief_comparison_reviews.py), [model](../backend/app/models/brief_review.py), [form/history](../frontend/components/brief-comparison-review.tsx) | test_brief_comparison_reviews; exact evidence hash, scoped version, immutable receipts and stale status, no approval or valuation writes |
| Evidence and research | [search](../backend/app/services/evidence_search.py), [citation validation](../backend/app/services/ai_citations.py), [claim cues](../backend/app/services/ai_claim_review.py), [local candidates](../backend/app/services/ai_citation_suggestions.py) | [evidence API](../frontend/lib/api/evidence.ts), [AI API](../frontend/lib/api/ai.ts); source/ownership/review-gate tests |
| Research review completion | [thesis decisions](../backend/app/services/thesis_review.py), [memo export](../backend/app/services/company_memo.py), [narrative origin](../backend/app/services/narrative_origin.py) | Exact event links, owner-scoped memo notes, preserving no-change/blocker receipts, per-generation claim provenance; company-memo, narrative-origin and research-review-completion tests plus review-recovery browser flows |
| Event AI interpretation | [mapper](../backend/app/services/dcf_variable_mapper.py), [research route](../backend/app/api/routers/ai_research.py), [panel](../frontend/components/dcf-impact-predictor.tsx) | Explicit disclosure, exact event basis, bounded structured output, policy checks and pending review; test_event_ai_workflow and event-ai-workflow browser checks |
| Scoped external AI permissions | [policy](../backend/app/services/ai_consent.py), [executor](../backend/app/services/ai_contract.py), [model](../backend/app/models/ai_consent.py), [router](../backend/app/api/routers/ai_consent.py), [schemas](../backend/app/schemas/ai_consent.py) | [client](../frontend/lib/api/ai-consent.ts), [Settings panel](../frontend/components/ai-consent-settings.tsx); test_ai_consent, test_ai_consent_routes, test_ai_consent_migration and ai-consent.spec cover default denial, owner/revision/scope checks, revocation, exact decision linkage and no automatic grants |
| Shared visual/navigation system | [style ownership](../frontend/styles/README.md), [style entry point](../frontend/app/globals.css), [page primitives](../frontend/components/page.tsx), [sidebar](../frontend/components/sidebar.tsx), [topbar](../frontend/components/topbar.tsx), [theme switch](../frontend/components/theme-switch.tsx), [chrome helpers](../frontend/lib/workspace-chrome.ts) | Bundled Geist fonts, light/dark tokens, route breadcrumbs, search shortcut, bounded tables and mobile focus/inert cleanup; workspace-chrome and frontend-navigation tests plus browser checks. [UI notes](geist-ui.md) |

### Portfolio and macro

| Work | Start here | Contract/client and verification |
|---|---|---|
| Portfolio | [router](../backend/app/api/routers/portfolios.py), [valuation](../backend/app/services/portfolio_valuation.py) | [pure contracts](../backend/app/schemas/portfolio.py), [API](../frontend/lib/api/portfolio.ts), [detail page](../frontend/app/portfolio/[id]/page.tsx); schema-boundary, portfolio performance/risk tests and runtime smoke |
| Historical portfolio replay | [recorded activity](../backend/app/services/portfolio_replay.py), [atomic corrections](../backend/app/services/portfolio_transaction_corrections.py), [snapshot capture](../backend/app/services/portfolio_analytics.py) | [replay regressions](../backend/tests/test_portfolio_replay.py), [snapshot labels](../frontend/lib/portfolio-replay.ts); dated positions/cash, purchase-date FX, current reconciliation, immutable legacy snapshots and corrected-activity hashes |
| Portfolio selected views | [overview](../frontend/components/portfolio/overview.tsx), [performance](../frontend/components/portfolio/performance-view.tsx), [activity](../frontend/components/portfolio/activity.tsx), [setup](../frontend/components/portfolio/setup.tsx) | Server-owned requests per URL tab; [period validation](../frontend/lib/portfolio-period.ts), portfolio-period and frontend-navigation tests |
| Portfolio list loading | [bounded server loader](../frontend/lib/server-portfolio.ts) | server-portfolio.test.ts checks concurrency, order and failure envelopes; both list pages share it and management omits unused analytics |
| Dated portfolio risk | [risk service](../backend/app/services/portfolio_risk_return.py), [valuation service](../backend/app/services/portfolio_valuation.py) | test_portfolio_risk_integrity checks independent covariance/marginal values, interval alignment, FX gaps, stale inputs, saved currencies and nonfinite outputs |
| Private portfolio context | [portfolio valuation](../backend/app/services/portfolio_valuation.py), [valuation alerts](../backend/app/services/valuation_alert_service.py) | [ownership regressions](../backend/tests/test_private_portfolio_context.py); persisted-owner DCF/thesis/alerts, matching event/company/change-log relationships and owner-only portfolio impacts |
| Macro analysis | [contracts](../backend/app/schemas/macro.py), [canonical routes](../backend/app/api/routers/macro_valuation.py), [compatibility adapter](../backend/app/services/macro_sensitivity_service.py) | top_down_macro_sensitivity, bottom_up_macro_sensitivity, macro_scenario_translation; frontend/components/macro and macro-review browser workflow |

### Providers and Research Lab

| Work | Start here | Contract/client and verification |
|---|---|---|
| Providers and ingestion | [providers](../backend/app/providers/), [ingestion](../backend/app/services/ingestion_pipeline.py), [market factory](../backend/app/services/market_data/factory.py) | [operations API](../frontend/lib/api/operations.ts), provider-health and source-specific tests |
| Official data adapter inspection | [data router](../backend/app/api/routers/data_adapters.py), [workflow](../backend/app/services/market_data/adapter_workflow.py) | [contracts](../backend/app/schemas/data_adapters.py), adapters_market tests; preserved originals, owned receipts, explicit provider/calendar/identity boundaries |
| Optional filing, PDF, transcript and vintage adapters | [source router](../backend/app/api/routers/source_adapters.py), [workflows](../backend/app/services/source_adapters/workflows.py), [extraction jobs](../backend/app/providers/extraction/jobs.py) | [contracts](../backend/app/schemas/source_adapters.py), adapters_sources tests; no automatic approval, isolated workers and explicit availability clocks |
| Research allocation, simulation, reports and peers | [lab router](../backend/app/api/routers/research_lab.py), [services](../backend/app/services/research_lab/), [schemas](../backend/app/schemas/research_lab.py) | adapters_research tests; private hashed receipts, explicit input/return basis and worker limits; [operator guide](adapters/README.md) |
| Portfolio history in Research Lab | [dated inputs](../backend/app/services/portfolio_research_inputs.py), [saved calculations](../backend/app/services/research_lab/portfolio_history_runs.py), [workflow screen](../frontend/components/research-lab/portfolio-history-panel.tsx) | [historical controls](../backend/tests/test_portfolio_research_inputs_qualification.py), [saved runs](../backend/tests/test_portfolio_history_runs.py), [four-company browser workflow](../frontend/e2e/portfolio-research-history.spec.ts) |
| Durable OpenFIGI jobs and saved research replay | [job routes](../backend/app/api/routers/source_jobs.py), [queue](../backend/app/services/market_data/source_jobs.py), [worker](../backend/app/workers/valuation_source_scheduler.py), [presets](../backend/app/services/research_lab/presets.py) | [PostgreSQL interruption tests](../backend/tests/integration/test_source_jobs_postgres.py) and [concurrent replay](../backend/tests/integration/test_research_presets_postgres.py) |
| Bounded price fetch and connectivity | [SDK jobs](../backend/app/services/market_data/yfinance_jobs.py), [daily cutoffs](../backend/app/services/market_data/sessions.py), [fixed-host JSON](../backend/app/providers/fixed_json.py), [probes](../backend/app/services/provider_connectivity.py) | test_yfinance_job_limits, test_market_history_window, test_alpha_vantage_limits, test_provider_connectivity; no secret environment in SDK children, explicit audit without invented data coverage |
| Market quote/history writes | [workflow](../backend/app/services/market_data/ingestion.py), [canonical router](../backend/app/api/routers/market.py), [quote compatibility router](../backend/app/api/routers/market_prices.py) | [transaction tests](../backend/tests/test_market_ingestion_workflow.py), [price-alert ownership tests](../backend/tests/test_price_divergence_ownership.py); audited configuration, atomic persistence, duplicate handling and caller-owned downstream alerts |
| Gemini connectivity | [adapter](../backend/app/providers/ai_provider.py), [audited probe](../backend/app/services/ai_provider_probe.py), [CLI](../backend/scripts/check_ai_provider.py) | [probe tests](../backend/tests/test_ai_provider_probe.py), provider and health tests; configurable model, header-only key, fixed non-private prompt and model-matched health evidence |

### Platform and data health

| Work | Start here | Contract/client and verification |
|---|---|---|
| Runtime/data health | [readiness](../backend/app/services/runtime_readiness.py), [health page](../frontend/app/data-health/page.tsx) | [health contracts](../frontend/lib/api/health.ts), route-security and readiness tests; batched column/constraint inspection retains missing-schema gates, with polling intervals owned by Compose |
| Data Health | [request loader](../frontend/lib/server/data-health.ts), [run summary](../frontend/lib/data-health-summary.ts), [overview](../frontend/components/data-health/health-overview.tsx) | One-pass recent-run indexes, concurrent explicitly selected audit, preserved failure envelopes; data-health and server-page-states tests |
| Data Health presentation | [diagnostics](../frontend/components/data-health/health-diagnostics.tsx), [providers](../frontend/components/data-health/provider-health.tsx), [processing](../frontend/components/data-health/processing-health.tsx), [health-ui](../frontend/components/data-health/health-ui.tsx) | Server-rendered domain panels; unavailable, empty and not-run states stay distinct; counts disclose the latest-100-run window |
| Read-path performance | [query budgets](../backend/tests/test_read_query_budgets.py), [provider health](../backend/app/services/provider_health.py), [portfolio risk](../backend/app/services/portfolio_risk_return.py) | Explicit relationship loading, SQL latest-price/run windows, owner-scoped history and price-age gates; tests guard query count and ORM row materialization |
| Request and ingestion security | [browser boundary](../frontend/lib/request-security.ts), [body cap](../backend/app/core/request_limits.py), [throttling](../backend/app/core/rate_limits.py), [public HTTP](../backend/app/providers/safe_http.py), [workbooks](../backend/app/services/workbook_safety.py) | test_security_boundaries, request-security.test.ts, route-security inventory; test included routers as well as direct health routes |

Find remaining tests with `rg --files backend/tests frontend/lib frontend/e2e`.
Tests are indexed by behavior/domain, not by historical task number.

## Repository layout

| Location | Start here |
|---|---|
| [Backend](../backend/README.md) · [Frontend](../frontend/README.md) | API, persistence and calculations in the backend. Pages, clients and browser tests in the frontend. |
| [Root scripts](../scripts/README.md) · [Backend scripts](../backend/scripts/README.md) | Command inventories include side effects and test environments. |
| [Data](../data/README.md) · [Knowledge base](../damodaran_knowledge_base_v1/INDEX.md) | Versioned references, fixtures and receipts in data. Doctrine and immutable originals in the knowledge base. |
| [Docker](../docker/README.md) · [CI](../.github/workflows/ci.yml) | Compose roles, image builds and verification jobs. |
| [Documentation](README.md) · [Agent rules](../AGENTS.md) | Current guides, scope and working conventions. |

## Runtime and dependencies

| Concern | Entry point | Responsibility |
|---|---|---|
| FastAPI | [main.py](../backend/app/main.py), [routes.py](../backend/app/api/routes.py) | Middleware, errors, health/readiness, authenticated route registration |
| Backend identity | [dependencies.py](../backend/app/api/dependencies.py), [route inventory](../backend/app/api/route_security.py) | Signed identity, owner scoping, intentional public exceptions |
| Frontend entry | [layout.tsx](../frontend/app/layout.tsx), [page.tsx](../frontend/app/page.tsx), [proxy.ts](../frontend/proxy.ts) | App shell, dashboard, sign-in redirect; dashboard router returns owned portfolio choices, funded default and latest stored snapshot |
| Server requests | [server-api.ts](../frontend/lib/server-api.ts), [server-auth.ts](../frontend/lib/server-auth.ts) | Runtime connection boundary, verified cookies, signed backend identity |
| Server actions | [domain actions](../frontend/app/actions/), [compatibility exports](../frontend/app/actions.ts) | Eight workflow owners; shared validation/error/revalidation helpers remain server-only; server-actions.test.ts verifies payloads, failures, redirects and versioned draft promotion |
| Basic form recovery | [retained action form](../frontend/components/retained-action-form.tsx) | Serializes saves, retains entries on failure, invalidates unmounted requests and confirms only completed actions; manual-research-controls and decision-journal browser checks |
| Browser requests | [proxy route](../frontend/app/api/backend/[...path]/route.ts), [transport.ts](../frontend/lib/api/transport.ts) | Same-origin authentication; HTTP, multipart, binary and parsing behavior |
| Shared response | [contract.ts](../frontend/lib/api/contract.ts), [common.py](../backend/app/schemas/common.py), [backend facade](../backend/app/api/schemas.py) | Pure envelopes, shared error identity, legacy compatibility exports |
| Database | [session.py](../backend/app/db/session.py), [models](../backend/app/models/), [migrations](../backend/alembic/versions/), [legacy preflight](../backend/app/db/migration_safety.py) | Ordered changes; test_legacy_migration_safety and integration/test_legacy_preservation_postgres guard populated legacy tables |
| Shared evidence preservation | [source guard](../backend/app/services/source_preservation.py), [document route](../backend/app/api/routers/raw_documents.py), [event route](../backend/app/api/routers/events.py) | test_review_preservation covers immutable source fields, dependent deletion and owned holdings |
| Processing visibility | [shared policy](../backend/app/services/processing_run_visibility.py), [history route](../backend/app/api/routers/processing_runs.py) | test_processing_run_visibility covers public counts/brief/dashboard and private owner history |
| Workers | [daily_brief_scheduler.py](../backend/app/workers/daily_brief_scheduler.py), [valuation_source_scheduler.py](../backend/app/workers/valuation_source_scheduler.py) | Separate deterministic briefs and queued public-source/draft refreshes; no external AI |
| Brief worker recovery | [schedule service](../backend/app/services/daily_brief_schedule.py) | Durable lease/run association, expired-attempt reconciliation and guarded completion; restart and PostgreSQL competing-worker tests |
| Configuration | [.env.example](../.env.example), [config.py](../backend/app/core/config.py) | Documented variable names and backend settings; never read secrets into docs |
| Runtime build | [Compose](../docker-compose.yml), [dev override](../docker-compose.dev.yml), [backend Dockerfile](../backend/Dockerfile), [frontend Dockerfile](../frontend/Dockerfile), [PostgreSQL Dockerfile](../docker/postgres/Dockerfile) | Python 3.14, Node 24, pinned PostgreSQL 16 binaries; signed dated OS updates in all three builds; source mounts opt-in |
| Dependency manifests | [requirements](../backend/requirements.txt), [package.json](../frontend/package.json), [lockfile](../frontend/package-lock.json) | Backend pinned dependencies; frontend declared ranges and exact resolved tree |

Backend [test requirements](../backend/requirements-test.txt) include the runtime
requirements plus pytest. The default Docker target excludes backend test fixtures;
unit/E2E builds select the test target. Do not prune another package solely because
a text search finds no import; extras, tooling and dynamic imports need checking too.

## API boundaries to preserve

- Backend: input validation and pure output contracts -> saved response assembly
  -> HTTP facade. Calculation services import narrow input/output contracts.
  The saved-response adapter still invokes non-writing pricing reconciliation.
  All legacy contracts now live in [domain schema modules](../backend/app/schemas/).
  The facade re-exports identical classes and literal aliases; pure contract
  imports cannot load HTTP, service or persistence layers.
- Shared backend envelopes live in schemas/common.py. Error handling and routes
  needing only envelope types import that module, not the legacy domain facade.
- Frontend: domain modules -> transport -> shared contract. Cross-domain types
  use type-only imports. lib/api.ts re-exports the old public surface so existing
  consumers need not all change at once. Never import that facade inside a domain.
- Server API code imports the shared contract, not browser endpoints. Keep its
  Next.js dynamic runtime boundary and signed authentication separate.
- Do not unify data-only and envelope-returning helpers by silently changing
  return shapes. Metadata-aware panels need the envelope; ordinary calls throw.
- Existing route aliases remain for compatibility. Use an observed registered
  path, not an inferred singular/plural or /api prefix.

## Source, tooling, and history boundaries

- Preserve the live database, original assets and the verified recovery set under the [retention policy](operations.md#essential-retention-policy). Local `tmp`, `scratch`, `output` and browser artifacts can hold unique review evidence. Check their contents and ownership before cleanup.
- Generated dependencies and build caches have a different lifecycle. The [Docker build rules](../.dockerignore) and [search exclusions](../.rgignore) keep them and raw source collections out of routine work.
- Project [workflow references](skills/README.md), the [repository skill package](../skills/README.md) and [local agent configuration](../.codex/) serve different purposes. The [retired tooling inventory](../scripts/retired/README.md) records inactive commands.
- Earlier decisions and checks are in the [archive](archive/README.md) and [workstream evidence index](workstreams/evidence/README.md).

## Safe verification entry points

- [Runbook](execution-runbook.md): source-mounted backend tests, frontend tests,
  production builds, isolated browser checks, migration/readiness diagnostics.
- [Test Compose](../docker-compose.test.yml): network-disabled backend tests,
  disposable SQLite default, read-only sources; no normal database or credentials.
- [Tooling Compose](../docker-compose.tools.yml): isolated Git/documentation and
  fake-Docker backup/restore checks, with shasum and executable temporary scripts;
  no Docker socket or normal database. Does not perform an actual restore drill.
- [CI](../.github/workflows/ci.yml): always-on repository checks, conservative
  [scope selection and final result gate](../scripts/ci_scope.py), full application,
  browser, security, and recovery jobs for code/configuration changes.
- [Schema boundaries](../backend/tests/test_schema_boundaries.py) and
  [API boundaries](../frontend/tests/api-boundaries.test.ts): import/compatibility rules.
- [Contract manifest](../scripts/check_api_contracts.py), [backend check](../backend/tests/test_contract_manifest.py),
  [frontend drift check](../frontend/tests/contract-drift.test.ts): 15 critical wire
  contracts, including envelopes, aliases, nullable values and brief enums. New
  domains must extend this explicit coverage before a generated-client migration.
- [Documentation checker](../scripts/check_docs.py): links, nested instructions,
  retired plans, heading anchors, directory guides, page/API/command completeness and context-size limits. No second
  generated full-tree listing to maintain. .rgignore keeps archived bodies, raw
  corpus, locks and large receipts out of broad searches; use exact paths when needed.
- [Workstream guard](../scripts/check_workstream_ownership.sh): disjoint path
  reservations and changed-path ownership; [tests](../scripts/test_workstream_ownership.sh)
  reject overlap and frozen/shared-file edits. Behavioral compatibility still
  requires contract tests and coordinated integration.
