# Backend operational commands

These commands use application services and the configured database. Run them
only in the intended environment from the [runbook](../../docs/execution-runbook.md)
or [Operations](../../docs/operations.md). A name beginning with check does not
imply that the command leaves no audit record.

| Command | Purpose | Access and effects |
|---|---|---|
| [compare_relevance.py](compare_relevance.py) | Compare priority, type and local ranking across 2,400 **Mock Data** trials | In memory only. No user data or provider calls. |
| [evaluate_related_search.py](evaluate_related_search.py) | Measure opt-in local passage suggestions against the frozen lexical questions | Disposable PostgreSQL database ending in `_e2e`. Uses temporary tables and checks owner and date filters. |
| [evaluate_passage_retrieval.py](evaluate_passage_retrieval.py) | Compare literal and hybrid passage ranking on the versioned questions and evidence | Offline evaluation. Reports answer ranks, false answers and filter failures. |
| [check_example_portfolio_reconciliation.py](check_example_portfolio_reconciliation.py) | Reconcile the four holdings and cash in the USD example against its dated prices, stored captures and returns | Read-only. Supply the portfolio and owner IDs, market date and replay date. |
| [check_sample_research_inputs.py](check_sample_research_inputs.py) | Recompute the Sample portfolio's research inputs and their fingerprint from recorded activity and public closes | Read-only. Supply the signed-in response or archived source-qualification receipt. |
| [check_financial_refresh_acceptance.py](check_financial_refresh_acceptance.py) | Verify a specific weekday's scheduled financial refresh against its parent, provider receipts, retained filing originals, issuer facts and owned drafts | Reads a consistent database snapshot and prints sanitized JSON. Repeat `--ticker` to pin the expected issuer list. |
| [verify_issuer_scenario_valuations.py](verify_issuer_scenario_valuations.py) | Reproduce four dated issuer valuations and their strict financial holds | Uses the versioned public source bundle and an in-memory database. Exercises normal preview, confirmation, retry, saved versions and export, and independently checks the cash flows and sensitivities. |
| [replay_financial_companyfacts.py](replay_financial_companyfacts.py) | Recompute complete SEC snapshot hashes and check repeat extraction for each requested US issuer | Reads retained originals from the installation and runs both extractions in a separate in-memory database. Supply one `--ticker` per issuer. Optional `--as-of YYYY-MM-DD` restricts the replay to originals already known by the end of that New York date. |
| [export_financial_review_labels.py](export_financial_review_labels.py) | Build local training examples from existing reviewed native SEC extraction decisions for selected issuers | Reads verified public source records, writes JSON to standard output and reports exclusions. A correction records reviewer judgment. |
| [export_adapter_contracts.py](export_adapter_contracts.py) | Export or check the registered adapter OpenAPI subset | Imports source schema without querying providers or the database; writes only the explicitly named output unless --check is selected |
| [check_public_providers.py](check_public_providers.py) | Explicit SEC, FRED, or market-provider connectivity probe | External request and persisted Processing Run; requires provider configuration and explicit security scope where applicable |
| [check_ai_provider.py](check_ai_provider.py) | One fixed Gemini connectivity prompt | External AI request and sanitized Processing Run; configurable model; no research or portfolio prompt |
| [check_portfolio_real_input_readiness.py](check_portfolio_real_input_readiness.py) | Audit one owned portfolio's persisted inputs | Read-only database access; requires portfolio and user IDs; missing inputs remain unavailable |
| [report_financial_coverage.py](report_financial_coverage.py) | Report source/financial coverage for an explicit scope and checklist | Read-only database access and a local report file; no fetching, promotion, or approval |
| [seed_assumption_methods.py](seed_assumption_methods.py) | Import reviewed India/country assumption workbooks | Database writes; requires all named workbooks under the configured workspace data path; no numeric fallback |
| [stage_adani_reference_data.py](stage_adani_reference_data.py) | Issuer-specific APSEZ source staging | Default refusal to apply; --apply creates/updates company, source, candidate, and draft records from hash-verified supplied PDFs |
| [finalize_adani_reference_data.py](finalize_adani_reference_data.py) | Finalize the scoped APSEZ reference workflow | Default refusal to apply; --apply can repair, review, promote, normalize, and refresh scoped records; explicit cutoff and source checks required |

To reproduce the four conditional November 12 models, run the following from the installed valuation build. The script reads the checked public input bundle, saves both versions per issuer in temporary memory, and emits a JSON comparison against its independent calculations.

~~~bash
docker exec market_intel_backend python -B backend/scripts/verify_issuer_scenario_valuations.py
~~~

The issuer-specific tools remain because their source contracts and regression
coverage are maintained. They are not onboarding steps or authorization to
restore the historical company universe. The current approved scope is in
[current state](../../docs/current-state.md).

To check the four-issuer scheduled run, execute the following in the backend runtime.

~~~bash
python backend/scripts/check_financial_refresh_acceptance.py --date 2026-12-07 --ticker AAPL --ticker NVDA --ticker META --ticker GOOGL
~~~

Exit 0 means all six kinds of step passed, including both FRED series and each
issuer's price history. Exit 2 means the New York run is pending or in progress.
Exit 1 flags a missing, incomplete, failed or unscheduled run. Exit 3 means the
checker could not access its database or configuration. The separate
`financial_evidence` result counts issuers with verified SEC filings, native
CompanyFacts evidence and an owned draft even when a price or FRED step fails.
Duplicate-only receipts can pass. The checker reports bounded filing scans and
the retained issuer snapshot used to verify the CompanyFacts source. Older
receipts lack the exact snapshot ID for that particular fetch and use the
current eligible issuer list unless the worker recorded its target snapshot.

The uncalled manual ledger smoke script is [retired](../../scripts/retired/README.md).
Its behavior is covered by [assumption-diff tests](../tests/test_assumption_diff_service.py)
and [version-integrity tests](../tests/test_assumption_version_integrity.py).

[Root tools](../../scripts/README.md) own repository checks, recovery, and broader
ingestion commands. The documentation checker requires every maintained command
in both directories to appear in its owning guide.
