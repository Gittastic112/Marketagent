# Feature Register

**The user accepted the local demo on December 7, 2026.** The local release covers Apple, NVIDIA, Meta and Alphabet, labeled Sample research and a separately sourced Apple Estimate. The signed-in installation reopened the example portfolio, research notes and rendered filing cover. [Installed browser check](../../data/reviews/integrated-installed-browser-20261207.json) · [Installed and published verification dates](../current-state.md#dated-validation)

First release: local research/demo using existing data, explicitly chosen October
17. The [scope revision](completion-tracker.md#scope-revision-approved-october-17-2026)
excludes genuine portfolio validation and defers Mac/off-device setup. This changes
acceptance scope, not capability status or the truth labels of stored records.

The installed release covers the four conditional issuer valuations, the dated USD example portfolio and the seven expansion sections. [Installed expansion](../../data/reviews/research-expansion-installed-20261207.json) The integrated candidate also carries the private research decision from its dated source through a separately confirmed valuation change. [Research workflow](../user-guide.md#review-a-filing-and-valuation) · [Verification by environment](../current-state.md#dated-validation)

Status meanings:

- **Built:** real persisted behavior with meaningful tests.
- **Partial:** useful foundation exists, but coverage or workflow is incomplete.
- **Prototype:** visible behavior is mocked or simulated.
- **Experimental:** implemented analysis with explicit unvalidated assumptions or scope.
- **Not built:** no usable end-to-end implementation.

| Product area | Status | Current boundary |
|---|---|---|
| Local sign-in and owner scoping | Built | Localhost only; not production identity |
| Company CRUD and setup workflow | Built | India lookup/source automation partial |
| Interim filing history and continued PDFs | Verified on isolated expansion build | Original SEC values, two amendments, public and recorded cutoffs, plus native ICICI Bank statement cells with separate and consolidated scope. [Scope and evidence](../../data/reviews/filing-period-workflows-20261207.json) |
| SEC filing ingestion | Built | Requires SEC identity/configuration. The December installation includes recent annual filings and amendments in the enabled CompanyFacts worker. Scheduled run 298 verified SEC evidence and drafts for all four companies. Shared macro revision exceptions remain visible on the run. [Installation status](../current-state.md#dated-validation) |
| RSS ingestion | Built | Feed quality and scheduling remain limited |
| Official India PDF upload | Built, manual | Identity-bound official guidance covers five NSE entries in the historical source checklist, with checked date and required reports. Upload/excerpt/page/currency/scale review remains manual; source selection is not financial approval |
| Financial extraction candidates | Built, coverage limited | Selected PDF/XBRL layouts produce reviewable candidates. Repeated evidence keeps source revisions; conflicting scopes/units block promotion. Full statements and independent certification remain open. |
| Financial review plan | Built, read-only | In the December 6 installation, changed evidence surfaces above the checklist with the prior revision, supporting component disclosures and issuer-filtered document search. [Financials walkthrough](../user-guide.md#review-a-filing-and-valuation) |
| Financial scenario comparison | Built, read-only | An explicit amount can be tested against the historical result for the same input and period. The strict view can withhold while the conditional view reports an assumption. [Four-issuer proof](../../data/reviews/financial-scenario-verification-20261206.json) |
| Outlook passage discovery | Built for annual SEC filings | Source refresh returns dated quotes and extracts explicit annual effective-tax-rate and capex ranges with their units, target year and conditions. Interim guidance revisions require separate review. Forecast scoring and training need later comparable outcomes. [Source checks and interim revisions](../../data/reviews/annual-guidance-ranges-20261206.json) |
| Extraction review label export | Built for native public SEC inputs in the four-company scope | Local export of eligible recorded decisions with original values and source groups for evaluation. [Command](../../backend/scripts/README.md) · [Learning criteria](financial-automation.md#learning-and-evaluation) |
| AI source-review evaluation | Qualified on selected responses | Six retained provider responses and nine controlled cases replay offline against versioned review expectations. [Evidence](../../data/reviews/brief-source-offline-evaluation-20261207.json) |
| Local text-extraction evaluation | Built, limited scope | Owned reports compare stored text with reviewed reference rows and retain hashes plus numeric/unit/period/locator results. Missing units fail; broader parser/AI quality is not certified. |
| Financial normalization/reconciliation | Built, coverage limited | Compatible explicit inputs and current promoted provenance are required. Historical normalized values are not automatically repaired or evidence of current database contents. |
| Exact PDF/text evidence | Built | Historical records can have coarse fallback |
| Events, scoring, and alerts | Built | Extraction remains primarily rule-based |
| Thesis notes and evidence ledger | Built | Private notes can attach to an observed company close and reopen from the thesis with the saved price basis. The contradiction workflow remains partial. |
| Company price history and key moments | Built, coverage limited | Stored comparable daily closes, markers for moves of at least 5%, company documents and linked events with their dates. Gaps and conflicting closes can withhold a change. [Walkthrough](../user-guide.md#inspect-a-price-move-and-pin-a-thesis-note) |
| Daily brief | Built with disclosed coverage | Deterministic assembly with stored-input windows, caps, exclusions, source metadata, and separate private review state. Historical unknown coverage remains unknown; linkage is not source verification. |
| Private Daily Brief source inbox | Built, review-required | Text/PDF intake, explicitly consented AI scanning, exact passages, search, pagination, reversible archiving, and bounded private brief snapshots. No automatic facts or model edits. |
| Company and portfolio research cards | Built with source limits | Dated filing-backed business excerpts and direct research navigation. Missing descriptions stay unavailable; Comps opens the reviewed-peer workspace. |
| Private-source input comparison | Built, with analyst review receipts | Quoted period/currency/scope labels, exact evidence, immutable analyst receipts, and stale-review rejection. Bounded to 50 sources; no semantic contradiction or corroboration certification. |
| Stored evidence search | Built | The installed expansion supports exact passage links, source versions and separate publication and observation cutoffs. Its production ranker uses lexical search. [Retrieval measurements](../../data/reviews/passage-retrieval-qualification-20261207.json) |
| Portfolios, holdings, cash, transactions | Built | No broker sync |
| Manual and provider-backed prices | Partial | Explicit Alpha Vantage, yfinance_personal, FMP, Massive and NSE MCP adapters; each provider's market/entitlement/adjustment limits remain. Configuration does not certify stored coverage or freshness |
| Source adapter intake | Built, review-required | SEC CompanyFacts and selected PDF tables, ALFRED snapshots, FMP/EarningsCall transcripts and supplied India disclosure metadata retain original evidence and Processing Runs. Optional OCR model inference remains unverified. |
| Durable source jobs and saved presets | Built for OpenFIGI and Research Lab | The worker checkpoints the original mapping response before finalizing the job. Research presets pin an owned input and output, and show version differences on replay. [Live source job](../../data/reviews/durable-source-live-20261207.json) · [Preset API](../adapters/README.md#research-calculations-and-exports) |
| Identity and calendar inspection | Built with bounded coverage | Research Lab resolves reviewed security histories by effective and knowledge dates. Exchange schedules distinguish verified sessions, closures, pending hours and missing notices. The BSE reproduction carries partial coverage. [Identity evidence](../../data/reviews/security-identity-sources-20261207.json) · [Calendar evidence](../../data/reviews/exchange-calendar-notices-20261207.json) |
| Research Lab | Supplied-series adapters installed. Owned-history workflows verified on the isolated candidate | Dated account evidence supports a recorded return report and separate hypothetical allocations and simulations. User-defined weights, fees, eligibility and original observations remain attached to the saved result. [Portfolio verification](../../data/reviews/portfolio-research-workflows-20261207.json) |
| Research navigation and artifact display | Built | Company/evidence search, exact-file price/FX review and Markdown memo/citation exports retain authentication and the saved artifact identity. [Installed and hosted checks](../current-state.md#dated-validation) |
| Portfolio valuation and exposure | Built | Current value, cash, exposures and concentration carry dated price evidence. Some older quotes have only a stored date |
| Portfolio performance and attribution | Built; research/demo scope | Recorded activity/FX replay, snapshots, TWR/MWR, attribution, and price risk. Legacy or corrected history stays provisional. Genuine activity and multi-currency certification are outside v1. |
| FCFF DCF and scenarios | Built | Dated drafts retain strict financial holds and explicit scenario assumptions through preview, confirmation, new versions and export. [Four-company calculation check](../../data/reviews/issuer-valuation-scenarios-20261206.json). Historical approved scenarios were removed; saved assumptions do not certify company facts. |
| Source-to-valuation refresh | Built, review-required | Owned queued SEC/FRED/price jobs update review-required drafts and retain cancellation history. Edits survive; facts/models are not auto-approved. Worker operation is opt-in and separately recorded. |
| Reverse DCF and diagnostics | Built | Failures and missing inputs are visible; results remain dependent on reviewed market and financial inputs |
| FCFE/DDM | Built, explicit-input single-stage estimates | Complete finite equity cash flows, cost of equity, growth, and shares required. Single-stage stable-growth estimates; historical outputs need a new saved version. |
| Financial-services and distressed engines | Built with explicit-input limits | Explicit equity/probability/recovery inputs and finite/convergence guards. Model-specific scenarios; unsupported supplementary/sensitivity methods stay unavailable. |
| Saved valuation output cards | Built with evidence limits | Shared stale/invalid/identity/currency/finite gates. Saved price inputs remain User Assumptions and diagnostic scores remain historical. |
| Scenario display integrity | Built with evidence limits | Owned model dispatch, explicit-zero preservation, saved currency, backend gaps, diagnostics, and request isolation. Shocks are not probabilities. |
| DCF implied pricing | Built with evidence limits | Saved income/book/revenue/margin basis replaces proxy earnings. Complete D&A evidence remains required for EBITDA; historical scores are not refreshed on read. |
| Relative valuation | Built with input-coverage limits | Dated saved models check source dates on included peer and target observations. A benchmark comparison requires a verifiable workbook edition by the model date. Each result retains its workbook or reviewed peer-set version. Currency, accounting definitions and economic comparability still require review. [Four-company outcome](../reference/valuation.md#november-12-four-company-valuation-exercise) |
| WACC and synthetic ratings | Built | Operating-lease capitalization remains incomplete |
| Assumption methodology selection | Built, review-required | Versioned US/India priors retain dataset/hash/cell provenance. Global labels, unsupported columns, incomplete inputs, and user judgment remain explicit. |
| Real options | Experimental | Owned saved-FCFF basis, explicit eligibility, and common-equity integration. Non-persisted supplemental analysis; legacy custom-base endpoints remain deprecated with separate limits. |
| Macro sensitivity | Built calculations, coverage limited | Explicit-input, non-writing calculations preserve missing/constant factors, chronological inputs, and partial coverage. No causal inference or complete provider/company coverage. |
| Weighted industry mapping | Built, provisional comparisons reviewed | Versioned mappings preserve manual edits. The November 21 issuer check found no saved industry mixes for the four selected companies. Their weights still need supporting disclosures. Historical mapping decisions remain traceable. |
| Damodaran source versioning | Built | The November 21 check matched twelve active US/India workbook hashes. Publication evidence for the exact versions by November 12 remains open. Parser support varies by workbook and column. |
| Data Health | Built | Configuration, freshness, failures, readiness, bounded run windows, and owner-scoped receipt diagnostics. On-request inspection is not continuous monitoring. |
| AI memo and narrative assistance | Partial | Exact citations, review gates, bounded claim cues, and retained review receipts. The selected delegated evaluation is not general accuracy or semantic certification. |
| External AI consent | Built, explicit permissions required | Append-only owner/provider/action grants, refusals, and revocations plus per-action disclosure. Every send checks current permission; migration and reads grant nothing. |
| Research sessions | Built | Not yet a unified research workflow |
| Market regime | Built | Bounded manual inputs and one stored FRED NFCI calculation. Options, liquidity, volume, and breadth remain manual without compliant automated adapters. |
| Broker sync | Not built | Security design required first |
| Public deployment | Not built | Security and operations gates unmet |
| Documentation architecture | Built with maintenance checks | Current guides are reachable from the docs index. Links, anchors, route and command inventories, the schema head and onboarding length are checked. |

## Next Status Changes Expected

The local demo and seven expansion sections are installed. The next activity is the five-business-day personal research study. [Study criteria](product-roadmap.md#after-the-full-product-is-built) · [Milestone tracker](completion-tracker.md#milestone-board) · [Adapter coverage and gaps](ui-adapter-worklist.md#implementation-backlog-from-the-zip)

Update this file when code changes a status. Put implementation proof in tests
and a dated archived checkpoint, not in additional columns here.
