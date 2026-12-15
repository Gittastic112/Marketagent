# Completion tracker: local research/demo release v1

**Accepted December 7, 2026. All ten milestones are complete for the scoped local research demo, totaling 100 of 100 acceptance points.** The signed-in installation reopened the Apple financial review and the example portfolio. Snapshot 26 reconciled the four Monday closes. [User decision](review-decisions.md#current-scope) · [Dated release evidence](../current-state.md#dated-validation)

The current scope covers four selected technology companies, hypothetical holdings and labeled Sample research. The sourced Apple valuation is a separate Estimate. Historical records below describe the earlier 12-company scope and the eleven scenarios removed November 5. [Scope and prerequisites](../limitations.md#confirmed-scope-and-input-checklist)

## What 100% means

M01–M10 score only the accepted demo. The [December expansion](../archive/plans/accepted-release-2026-12-07.md#source-and-expansion-prerequisites) has its own dated evidence. The [new roadmap](product-roadmap.md#immediate-delivery-order) uses S identifiers. Never carry this percentage into that cycle.

A local, single-user research/demo app using the existing database for the four
selected companies, daily prices, reviewed financials, explainable valuation and an
evidence-linked daily review. Existing portfolio examples retain their Mock Data or
User Assumption labels and USD reporting; this release does not certify real trading
records or genuine multi-currency portfolio performance. The exact company/security
selection and user assumptions remain in the [single ledger](../limitations.md#confirmed-scope-and-input-checklist).
Earlier company selections are historical, not a live market-cap ranking or the
current four-company scope.

The release is complete when all ten gates pass under the explicitly revised scope
below, the research/demo workflow works, and remaining limitations are visible.
An implemented manual India/report-review path can pass; pretending an unimplemented
automated feed works cannot. Public-source financial review still requires evidence
and explicit decisions. Existing examples do not become real activity or approved
financial statements because the release is a demo.

Public hosting, broker integration/trading, real-time feeds, prohibited scraping,
paid provider expansion, a Sheets alternative and unused workbook parsers are
outside this release. Experimental methods with no validated consuming workflow
must be clearly unavailable or explicitly experimental, not quietly counted as
complete. Scope additions require a new version of this plan and an explicit
decision; do not move the denominator to manufacture progress.

## Scope revision approved October 17, 2026

The user explicitly chose: "Make the first release research/demo only and use our
existing data. I'll handle the Mac settings and backup later." This supersedes the
original genuine-portfolio release requirement. The ten milestone IDs and weights
stay fixed; no gate becomes passed merely because its scope changed. At that scope
revision only M01-M02 were accepted; November 2 verification additionally closes M03-M04.

| Original check | First-release treatment | Evidence still needed |
|---|---|---|
| M03-04 host settings; M03-07 off-device recovery | Deferred by the user, not passed | Keep exact follow-up in the limitation ledger. Local application authentication, localhost bindings and coordinated database credential rotation remain in scope |
| M05/M06 financial and valuation reviews | In scope; remaining choices delegated October 17 | Evidence-based decisions, version checks, rationale and source/assumption distinctions recorded in the decision log; five explicit Apple approvals retained |
| M07-05/06 real activity and multi-currency proof | Genuine records are outside this first release | Use the existing labeled examples, preserve input/freshness gaps and verify displayed outputs against their stated basis. No fabricated trades or claim of real portfolio accuracy |
| M10-02 populated-backup rehearsal | Initially deferred. The December 7 isolated upgrade of the retained expansion backup supplied the missing evidence. | Older guarded migrations still need an affected backup and a reviewed conversion. [Verified versions and limits](../../data/reviews/populated-legacy-upgrade-20261210.json) |
| M10-04/05/07 release acceptance | The user accepted the scoped release on December 7 after the technical checks. The five-day study is deferred until the full product is built. | Restart, retry and resource checks have dated evidence. Track the [post-build study](product-roadmap.md#after-the-full-product-is-built) separately. |

Use the revised treatment when evaluating the original checklists below. An open
checkbox for a deferred requirement preserves the original full-release obligation;
it is not a blocker for this research/demo profile and must never be marked passed
without its original evidence. Public deployment, broker integration and new local
fixture databases remain outside authorization. Official source records keep their
provenance; the scope change does not relabel them as Mock Data.

Later on October 17 the user delegated remaining research/demo choices and asked
for a record to revisit. The [decision log](review-decisions.md) and its versioned
register own those choices. This replaces routine individual approval requests;
it does not waive source evidence, source/candidate version checks, genuine test
execution or personal sign-off. Record delegated agent review separately
from personal user approval and independent reference certification.

## How to execute a percentage request

- **"Finish 10%"** means finish M01 and its acceptance gate. **"Finish 40%"** means
  finish every unfinished milestone through M04 in order.
- **"Finish the next 10%"** means the earliest unfinished milestone. If M01 is
  partly done, finish it first. Never silently select ten arbitrary tasks.
- Each milestone contributes ten **acceptance points**, not ten percent of hours,
  code, complexity or remaining effort. No credible effort percentage is available
  without executing the remaining work. Do not claim a milestone fraction as an
  engineering-time estimate.
- Follow the active build section in the handoff. If a required input is missing, record the missing source or decision in the ledger and keep the section active until it is resolved or its scope is explicitly revised.
- Keep stable IDs and dated proof. Carry forward checks whose inputs and behavior still match. Close the gate when every in-scope item passes, record the evidence here and move the handoff. Reopen a gate if its evidence is invalidated.

The [roadmap](product-roadmap.md#immediate-delivery-order) owns build order. The [workspace packages](../archive/plans/research-workspace-plan.md#delivery-sequence) and [adapter packages](../archive/plans/ui-adapter-worklist.md#implementation-backlog-from-the-zip) supply implementation detail for their consuming section. The [feature register](feature-register.md) records capability status, the [ledger](../limitations.md) records gaps and the [workstream guide](../workstreams/plan.md) governs assigned edits.

## Milestone board

| Gate | Cumulative target | Deliverable | Depends on | State | Evidence |
|---|---:|---|---|---|---|
| M01 | 10% | Measured, lean, reproducible local foundation | None | Accepted October 10 | [Rollout and browser proof](../archive/checkpoints/2026/m01-foundation-complete-2026-10-10.md) |
| M02 | 20% | Clear code and folder ownership | M01 | Accepted October 11 | [Ownership and validation checkpoint](../archive/checkpoints/2026/m02-ownership-2026-10-11.md) |
| M03 | 30% | Reliable recovery and local security | M02 | Accepted November 2 for research/demo scope | [Rotation and scoped acceptance](../archive/checkpoints/2026/local-credential-rotation-2026-11-02.md), [recovery](../archive/checkpoints/2026/m03-recovery-2026-10-11.md), [security](../archive/checkpoints/2026/m03-security-2026-10-11.md) |
| M04 | 40% | Dependable identities, prices and ingestion | M03 | Accepted November 2; prerequisite closed | [Acceptance basis](../archive/checkpoints/2026/local-credential-rotation-2026-11-02.md), [identity and ingestion](../archive/checkpoints/2026/m04-ingestion-2026-10-11.md), [consuming pages](../archive/checkpoints/2026/m04-m09-coverage-2026-10-12.md) |
| M05 | 50% | Reviewed financial coverage for the scoped universe | M04 | Source and scenario dispositions checked for all four issuers. Financial implementation and the issuer handoff are complete. Scheduled run 298 verified all four issuers and drafts. Its shared NFCI child retained earlier values for 89 differing observations. [Dated financial outcomes](../../data/reviews/financial-refresh-followup-20261207.json) | [Four-company check](../../data/reviews/financial-scenario-verification-20261206.json), [operating procedure](../operations.md#valuation-source-refresh) |
| M06 | 60% | Consistent valuation and sensitivity | M05 | Four conditional issuer calculations and all seven checklist items have supporting evidence. Both portfolio screens withhold an ordinary valuation gap for a conditional Base version and retain the dates behind that decision. The installed replay matched all four issuers. M05’s scheduled evidence closed on December 7. | [Installed verification](../../data/reviews/valuation-release-20261206.json), [Four issuer valuations](../../data/reviews/issuer-valuation-scenarios-20261206.json), [browser and concurrent-save checks](../../data/reviews/valuation-ui-verification-20261206.json) |
| M07 | 70% | Truthful example portfolio history and performance | M06 | USD demo verified in the installed release. Friday snapshot 25 and both November captures reconciled. [Installed result](../../data/reviews/example-portfolio-reconciliation-20261206.json) | [Two-date USD reconciliation](../archive/checkpoints/2026/integration-review-2026-11-19.md#reproduction-and-interpretation), [existing-example verification](../archive/checkpoints/2026/us-financial-and-ai-review-2026-10-18.md) |
| M08 | 80% | Connected daily research and review | M07 | The connected journey passed on the production candidate, including a retained assumption, an explicit change, preserved versions and a resolved retry. [Signed-in research exercise](../../data/reviews/connected-research-ui-20261206.json) | [Private brief context](../archive/checkpoints/2026/m08-private-brief-context-2026-10-11.md), [delegated interpretation review](../archive/checkpoints/2026/us-financial-and-ai-review-2026-10-18.md) |
| M09 | 90% | Complete browser workflows and measured responsiveness | M08 | December 6 images passed 115 cases, including three delayed-provider cases. The final dropdown correction passed 65 affected workflows and 360 rendered checks. | [Final browser matrix](../../data/reviews/production-browser-matrix-20261206.json) · [Existing-data audit](../archive/checkpoints/2026/valuation-review-and-browser-audit-2026-11-02.md), [published CI and installed checks](../current-state.md#dated-validation) |
| M10 | 100% | Accepted local research/demo release | M09 | The reviewed financial, valuation, portfolio and research inputs are frozen. The qualified images were installed at 02:20 New York. The guard verified all five roles and data preservation. The live postcheck, installed portfolio calculations and resource checks passed. The signed-in interface reopened the portfolio, research notes and rendered filing. The financial update subsequently passed installation checks. The user accepted the scoped demo on December 7. [Acceptance record](review-decisions.md#current-scope) · [Switch record](../../data/reviews/integrated-switch-20261207.json) | [Qualified release](../../data/reviews/integrated-contrast-release-20261207.json) · [Reviewed inputs](../../data/reviews/local-research-inputs-20261206.sha256) · [Recovery and release preparation](../archive/checkpoints/2026/release-readiness-2026-10-17.md) |

October 12 recovery and coverage evidence remains linked in the preceding
checkpoints. The [October 13 connected-workflow checkpoint](../archive/checkpoints/2026/m05-m09-workflows-2026-10-13.md)
closes M05-06, M06-05, M08-03/06/07 and verifies all M09 technical checks. Its recorded
official-source morning flow and separate due-cycle test preserve their distinct
source/fixture boundaries. Final return labels, affected browser flows, measured
process-cold/warm profiles and normal rollout are verified. Evidence review remains
open; November 2 closes local credential work. The scope revision separates deferred host/
off-device work and out-of-scope genuine activity in the [single ledger](../limitations.md).
M04's verified checks are accepted after the M03 prerequisite closes. PR4's five
post-merge checks supersede the older 6e2a6f8b matrix as remote evidence. The [November completion pass](../archive/checkpoints/2026/independent-completion-2026-11-04.md) records new briefing/consent/runner source and its separately dated validation. The [November audit](../archive/checkpoints/2026/valuation-review-and-browser-audit-2026-11-02.md) retains earlier existing-data browser proof. The financial ledger retains the gaps in strict historical inputs. The December 7 acceptance covers the local research/demo profile. The December 7 scheduled receipt satisfies the scoped M05 operational check. M06 through M09 have their dated technical evidence.

The [acceptance prerequisites](../limitations.md#acceptance-prerequisites)
identify which checks need company evidence, user decisions or a separate recovery exercise.
October 13 follow-up prepares a read-only financial/AI review packet and disables
the legacy self-scoring extraction command; neither preparation confers approval
or changes the acceptance total.

## M01: measured, lean, reproducible foundation

Owners: Compose files, backend Dockerfile/requirements, repository tooling.

- [x] M01-01 Measure repeated container CPU/RAM, restart state, actual ports and
  Docker image/cache/volume usage. Separate startup load from idle behavior.
- [x] M01-02 Identify disposable caches versus persistent volumes, backups and
  source material. Perform bounded cache cleanup and record before/after usage.
- [x] M01-03 Separate backend runtime/test dependencies and image targets; exclude
  unrelated folders and nested environment files from the backend build context.
- [x] M01-04 Make the backend the sole normal startup migration owner. Workers
  wait for its healthy schema; make pgAdmin opt-in without automatic restart,
  constrain development watching and align the dev heap with its memory limit.
- [x] M01-05 Obtain working Git, inventory tracked/untracked/prior changes, and
  preserve a source baseline with HEAD/status and a verified source-only safety
  archive. Protected environment paths are excluded; prior work is preserved.
  The checkpoint records the published source baseline for later integration.
- [x] M01-06 Rebuild and apply the validated configuration to the normal app in
  a controlled maintenance window after M03's current-backup preflight. Verify
  source/image identity, worker commands, readiness and idle resources; retain
  the existing source-worker stopped state unless its external-fetch operation
  is explicitly resumed. Do not read protected environment files through tools.
- [x] M01-07 Complete the existing full backend/frontend/type baseline, API/schema
  boundary checks and representative disposable browser smoke; record inherited
  failures separately. The October 10 infrastructure checks alone do not close this.

Gate: a preserved source baseline, passing gates and a normal runtime known to
match it. M03's backup preflight is reusable existing tooling, not a dependency
on finishing M03; fix/verify it first if current recovery cannot be trusted.
No database reset, volume removal or new provider call is needed for cleanup.

Accepted October 10: [dated evidence](../archive/checkpoints/2026/m01-foundation-complete-2026-10-10.md)
includes a 109-table backup/restore comparison, identical post-rollout fingerprints,
source/image checks, disposable functional workflows and authenticated normal
desktop/mobile checks after the dependency patch. The unchanged route-timing gate
passed on repeat after one slow local sample; the checkpoint and PR retain results.
Existing normal screens show **Mock Data**; this foundation
gate does not certify genuine-input portfolio coverage or complete M03 recovery.

## M02: clear code and folder ownership

Owners: [code map](../code-map.md), actual callers and contract tests.

- [x] M02-01 Classify every root script and generated directory using Git history,
  caller searches and the runbook. Relocate retained one-off scripts under an
  explicitly retired tooling directory; preserve necessary compatibility entry
  points. Remove only proven generated/unused artifacts and record exact paths.
- [x] M02-02 Extract server actions from the 1,188-line frontend action collection
  by company, evidence, portfolio and valuation workflow. Keep old named imports
  working; share only validation/error/revalidation helpers that have real callers.
  Test payloads, auth, redirects, errors and save behavior, not just source text.
- [x] M02-03 Extract remaining legacy backend contracts by domain, starting with
  brief contracts in W1 when needed. Keep identical legacy class exports and
  public OpenAPI compatibility. Pure contracts must not import HTTP or persistence.
- [x] M02-04 Split peer review, benchmark parsing and assumption autofill where
  responsibilities actually diverge. Inspect the 1,769/1,459/1,246-line owners;
  preserve atomic writes, receipt hashes and input provenance. File size alone
  does not justify a move. Keep one authoritative market-provider factory.
- [x] M02-05 Separate the largest UI orchestration from presentation, beginning
  with Data Health, peer review and draft review. Retain loading/error/partial/
  stale/not-configured/Mock Data states and request identity isolation.
- [x] M02-06 Establish contract-drift verification for frontend/backend types
  before any generated-client migration. Preserve aliases, envelopes and error
  identity. Retire an alias only after callers and compatibility tests allow it.
- [x] M02-07 Update the existing code map and add focused dependency/import guards.
  Verify public API equality, ownership, affected workflows and browser behavior.

Gate: each changed workflow has one clear owner and no broken callers or source
loss. Keep the current modular monolith and database. Do not add microservices,
a second provider factory or a catch-all utilities framework for folder tidiness.

October 18 [maintenance audit](../archive/checkpoints/2026/repository-hygiene-2026-10-18.md)
adds compact agent navigation, bounded searches and comprehensive generated-file
exclusions, removes the obsolete tree listing and verified caches, and preserves
all runtime images/volumes. That checkpoint maintained M01/M02 at 20 acceptance points.

## M03: reliable recovery and local security

Owners: backup/restore scripts; [Workstream W5](../workstreams/plan.md#9-w5-consistent-backup-and-recoverable-evidence);
[security reference](../security.md).

- [x] M03-01 Make the backup manifest and dump describe the same database snapshot
  during concurrent writes. Version the format and explicitly handle old backups.
- [x] M03-02 Verify both document_assets and private brief-source PDF bytes, full
  table inventories and content fingerprints. A table-count match alone is insufficient.
- [x] M03-03 Restore a fresh backup into a separate disposable PostgreSQL instance,
  verify the intact migration chain and asset bytes, and test failure recovery,
  worker stop/resume and interruption. Never replace the normal database for a test.
- [ ] M03-04 Complete host/configuration checks with the operator where access is
  required: least-privilege local administration, DB/admin credential rotation
  with persisted roles, disk encryption and encrypted off-device key/backup recovery.
  November 2 verifies the in-scope database rotation, app authentication and local
  ports. Host/off-device obligations remain explicitly deferred; pgAdmin stays disabled.
- [x] M03-05 Bound expensive PDF parsing and review remaining fixed-host outbound
  clients, uploads, CSV exports and owner access. Test malicious/oversized input,
  cross-owner resources, request forgery and sanitized failure messages.
- [x] M03-06 Lock/reproduce the supported dependency environment, scan runtime and
  test dependencies plus container OS packages, and document update/rollback steps.
  Evaluate image/action pins without silently upgrading dependencies.
- [ ] M03-07 Demonstrate off-device recovery and document backup retention and
  maintenance cadence. Scheduling a job requires an explicit scheduling request.

Gate: repeatable restore evidence and closed local-release security blockers.
Public deployment remains outside scope even after this gate passes.
Accepted November 2 under the existing scope revision; see the
[credential checkpoint](../archive/checkpoints/2026/local-credential-rotation-2026-11-02.md).
The original deferred checkboxes are retained without claiming their completion.

## M04: dependable identities, prices and ingestion

Owners: providers, market-data ingestion, source worker, Processing Runs and Data Health.

- [x] M04-01 Verify all ten scoped companies plus the separately selected GOOGL
  holding identity, exchange, currency, share class and issuer mapping. Do not
  silently replace an NSE security with an ADR or GOOG with GOOGL.
- [x] M04-02 Verify configured SEC, personal-use price, FRED and AI connectivity
  using explicit audited probes. Separate configured, last success, stale,
  failed, rate-limited and unavailable; no implicit provider fallback.
- [x] M04-03 Make daily-close cutoffs/timezones explicit for US/India markets,
  distinguish final history from quotes, and verify bounded/idempotent history
  updates. Document provider timestamps/delay when unknown.
- [x] M04-04 Exercise queue restart, failure/retry, weekday/DST scheduling, overlap
  prevention and source-worker stopped/disabled states. Every external attempt
  needs a truthful Processing Run. Preserve manual draft edits.
- [x] M04-05 Finish a reliable official India source selection/manual intake path
  with identity, dates and evidence locators. Add automation only if access is
  compliant and tested; otherwise label the manual step clearly.
- [x] M04-06 Surface missing price/FX/financial coverage and provider health at the
  consuming page. Keep unsupported FMP/market-regime/Sheets paths visibly unavailable
  or out of normal navigation rather than suggesting they are live services.
- [x] M04-07 Run recorded genuine-source checks plus deterministic failure/duplicate/
  freshness tests. External source failure blocks that coverage claim, not all development.

Gate: daily source inputs and their gaps are reproducible and visible across the
scoped universe, without silent fabrication, source promotion or external AI reads.

## M05: reviewed financial coverage

November 12: [selected-company review](../archive/checkpoints/2026/handoff-review-2026-11-12.md)
applied 181 checked historical candidates for NVIDIA, Meta and Alphabet, adding
nine annual periods alongside the existing Apple history. An original-report
follow-up approves five holds. The [completion review](../../data/reviews/financial-review-completion-20261112.json)
resolves the final eleven holds and adds 143 facts/calculations with precise
accounting scope. The existing Apple Estimate remains unchanged. No selected
candidate remains pending. The [five-input review](../../data/reviews/financial-five-input-review-20261112.json)
adds 47 source-backed records and resolves twelve annual values across four
company/input slots. Apple/NVIDIA reach 10/13 source-linked fields per year;
Meta/Alphabet remain 8/13. Missing accounting/equity-claim inputs and industry allocation
remain in the [current ledger](../limitations.md#selected-company-review-follow-up).
The November 19 review brought the count to five supported combinations, including Alphabet’s carrying-value Estimate. Fourteen remained partial and one was held. The November 21 check found eight eligible revenue and net-income revisions across four issuers. At that point M05-03 and M05-05 were open. [Four-company receipt](../../data/reviews/issuer-workflow-verification-20261121.json)

On December 6 the user authorized scenario assumptions alongside strict historical inputs. The amended gate allows a conditional result with a stated period, amount, basis and cutoff. It still requires the system to carry each hold into the model and to show whether a used benchmark was historically available. The 20 original historical combinations retain their dispositions. The installed worker produced scheduled receipt 298 on December 7. All four issuer checks passed. The shared macro child held differing observations for review. Isolated source comparisons retain their own evidence. [Scope decision](review-decisions.md#review-authority) · [Build and qualification](financial-automation.md)

Owners: extraction, normalization, source certification; [Workstream W2](../workstreams/plan.md#6-w2-reviewed-usindia-financial-source-coverage).

October 17 [parser and review follow-up](../archive/checkpoints/2026/release-readiness-2026-10-17.md)
recovers the eight selected Airtel/SBI entries previously skipped. All selected
references now have candidates. The ten-company
packets and accounting-note topics retain exact sources and blank human decisions.
Selected numeric agreement is not independent reviewed-reference certification.
The user approved M05-AAPL-01 (two FY2023 cash figures/separate definitions),
M05-AAPL-02 (four FY2025 debt/lease figures, subtotals and accounting separation),
M05-AAPL-03A (three FY2025 share counts, units and separate historical uses), and
M05-AAPL-03B (four FY2025 payout figures, units, signs and definitions), and
M05-AAPL-04A (US domicile, USD and FCFF DCF) on October 17.
Guided receipts pin exact source scope without changing the original broad batches.
The narrow FY2025 shares/payout reviews retain their explicit user approvals;
subsequent source decisions below are separately recorded delegated agent reviews.
Remaining review choices are delegated and logged. M05-AAPL-04B selects separate
industry comparisons while a final services allocation and appropriate ratio
weights remain evidence work. Six audited January 2026 US versions were imported
into the existing database: 1,131 typed rows, six successful runs and 27 selected
cell checks; 102 other tables unchanged. The [October 18 HDFC checkpoint](../archive/checkpoints/2026/hdfc-reviewed-normalization-2026-10-18.md)
resolves all 56 selected unit gaps and applies 64 reviewed source entries to two
March 31 periods, yielding 60 distinct reported facts and eight supported normalized
metrics. Source locators/revisions remain; four duplicate projections created by
the first promotion were corrected with a retained receipt. Missing inputs remain
unavailable. Broader company reconciliation, notes, valuation bridges and mappings
remain open. This partial M05-03/04 evidence earns no new acceptance points.
The subsequent [US/AI checkpoint](../archive/checkpoints/2026/us-financial-and-ai-review-2026-10-18.md)
reviews ten original US reports and 402 selected candidates: 355 are approved and
applied, while 47 selected gaps remain held. Six securities now have 18 reviewed
annual periods and 248 supported normalized values, verified in 12 normal browser
views. The subsequent [India review](../archive/checkpoints/2026/india-financial-review-2026-10-18.md)
adds four issuers, 492 source occurrences, 456 facts, 12 periods and 72 normalized
values. The [latest HDFC review](../archive/checkpoints/2026/hdfc-latest-history-2026-10-22.md)
adds FY2026 and bonus-adjusted FY2025 comparatives, preserving FY2024 and one explicit
EPS exception. At that historical checkpoint, all 11 scoped securities had 33 periods and 332 normalized values.
Six new normal views pass. M05-04 verifies selected reviewed histories and retained
prior values. M05-HDFCBANK-15 adds 24 exact checks for issued shares, awards,
provisions, parent earnings, equity scope and segment eliminations. Its source
notes identify exceptional earnings and tax items without inventing recurring
profit or current option value. Complete bridges and mappings remain M05-03/05
work. No new acceptance points are earned. Mac settings/backups remain deferred.

The [October 22-24 follow-up](../archive/checkpoints/2026/m05-industry-and-accounting-2026-10-24.md)
adds seven provisional revenue mixes, four single-industry comparisons and six
verified India benchmark versions. Proper sales-to-capital aggregation replaces
ratio averaging; unsupported growth/return/financing blends remain unavailable.
Selected India notes retain exact tax, minority, dilution and segment treatments.
Three reviewed Amazon after-tax equity-method losses now reconcile its reported
profits. Its failed post-commit audit is retained; independent backup comparison
verifies unchanged original values and the exact source-link refresh. Current
totals: 33 periods, 904 facts, 978 revisions and 332 normalized values. Twenty-six
normal browser views pass for that earlier batch. The [October 24 follow-up](../archive/checkpoints/2026/m05-m06-ui-and-financing-2026-10-24.md)
checks 66 financing/cash/lease cells and 36 equations; two existing Alphabet entries
are promoted with their USD1m component discrepancy retained. Current totals are
906 facts, 980 revisions and 336 normalized values before the borrowing review.
M05-DEBT-21 then verifies 34 original cells, four inline facts and 12 equations
across five retained reports. Runs 152-159 add 23 unchanged historical candidates
for NVIDIA, Alphabet and Microsoft; six Alphabet face totals and one unsupported
NVIDIA commercial-paper zero stay held. Historical checkpoint totals: 33 periods, 929 facts,
1,003 revisions and 336 normalized values. All 906 earlier facts and all normalized
amounts/units/warnings remain unchanged. Thirty-six fresh normal browser views pass.
The November [financial follow-up](../archive/checkpoints/2026/release-publication-and-financial-followup-2026-11-02.md)
brings selected draft reviews to 274, including 11 unavailable comparison-price
acknowledgements; 31 initially unavailable fields remain unreviewed. Complete award/dilution/accounting
inputs and Reliance allocation remain missing, so M05-03/05 and the milestone
gate stay open. No model is promoted or acceptance percentage increased.

November 4 [disclosure follow-up](../archive/checkpoints/2026/company-disclosure-followup-2026-11-04.md)
retains 16 additional originals and 11 inactive research notes. Named SBI subsidiary
and Yes Bank closing award counts, ICICI AMC parent-share overlap, retail internal
financing and selected Airtel ownership scopes are verified. Missing claim values,
full settlement bridges, merger comparability and Reliance external-revenue mapping
remain separate gaps. The November 3 approved models and financial histories are
unchanged; no additional milestone acceptance points or actual-use days are claimed.

- [x] M05-01 Build an issuer/period/source checklist for the scoped US/India
  companies using the existing AAPL/APSEZ certified paths as references. Record
  required source documents and human-review dependencies before execution.
- [x] M05-02 Verify parser coverage against independent reviewed references,
  including a new US issuer/layout and India non-bank/bank layouts. Cover units,
  currency, dates, fiscal periods, duplicate/revised facts and exact source hashes.
- [x] M05-03 Under the December 6 scope, reviewed historical claims and held totals are distinguished for all four issuers. Reproduced eligible figures and conditional financing subtotals in the comparison API. The issuer ledger retains incomplete bridges and award/dilution evidence. [Scope and results](../../data/reviews/financial-scenario-verification-20261206.json)
- [x] M05-04 Review/promote only approved candidates and normalize histories for
  each scoped issuer. Keep issuer and security/share-class evidence distinct and
  preserve the provenance of previous reviewed values.
- [x] M05-05 Under the December 6 scenario scope, record each issuer’s country, currency and industry disposition. Exclude the twelve historically unverified workbook versions and all unreviewed weights. Verified that explicit scenarios using no benchmark survive a draft refresh. Historical weighted mappings remain unavailable. [Delegated disposition](../../data/reviews/research-demo-decisions.json) · [Issuer-specific tested fields](../../data/reviews/financial-scenario-verification-20261206.json)
- [x] M05-06 Complete the source -> candidate -> review -> normalized financial ->
  draft browser path, including corrections, stale evidence and rejected promotion.
- [x] M05-07 Produce a per-company evidence matrix with supported statements,
  dates, missing fields and model suitability. No unaudited row earns certification.
- [x] M05-08 Verified scheduled parent 298 and its 14 children. The four issuer sources, duplicates and drafts were verified. Shared NFCI child 300 retained prior values on 89 source conflicts. The original parent remains partial. The official vintage comparison independently accounted for all 89. [Revision comparison](../../data/reviews/nfci-vintage-reconciliation-20261207.json) · [Source and price checks](../../data/reviews/financial-refresh-followup-20261207.json) The installed backend, frontend, database and financial worker passed their December 6 checks. A read-only [replay of four retained SEC sources](../../data/reviews/financial-source-preflight-20261206.json) verified 528 observations and zero additional inserts on repeat. Manual checks can verify the scheduled worker’s four issuer outcomes, source links and duplicate handling. Preserve the original receipt and any later repair. [Installation](../../data/reviews/financial-automation-release-20261206.json) · [Dated check](../operations.md#verify-an-unattended-financial-run)

Under the approved December 6 scope, each issuer needs a checked historical view, explicit holds for incomplete inputs and a separately labeled conditional view. Disclose the version and weights of any industry prior the model uses. Give the valuation section the exact source references and scenario assumptions for its independent calculation. [Current delivery order](product-roadmap.md#immediate-delivery-order)

## M06: consistent valuation and sensitivity

Owners: deterministic engines, saved-input contracts and valuation panels;
[Workstream W4](../workstreams/plan.md#8-w4-trustworthy-sensitivity-calculations).

On November 3 the user approved eleven historical research scenarios, then saved as models 2–12. They were removed on November 5. Independent calculations and 82 normal desktop/mobile views
pass, including six scenarios per model. Direct-rate review, absent funding keys,
required-value gates and bank promotion are repaired. Unavailable funding grids
do not invent financing inputs. The approval explicitly does not certify complete
company facts, current fair value or actual use. It therefore closes the selected
research-model work without silently closing the broader M05/M06 company-basis
acceptance gates or adding cumulative acceptance points.

November 2 verifies full-unit suggestions, model-specific draft reviews, source
checks before promotion, queued cancellation and repaired mobile controls. Saved
sensitivity centers and reverse calculations agree with their saved input basis;
this does not approve the assumptions. The checkpoint retains failed test-harness
runs separately from repaired product defects. The later financial pass repairs
review-only saves and removes fabricated calendar dates without altering stored
amounts. M06-04/07 remain open for complete
company-basis proof; no acceptance points are added.

October 24 installs compact mix summaries, readable warnings and a save/cancel
gate before drafting from saved weights. M06-BRIDGE-01 and M06-DEBT-02 separate
historical carrying/face amounts, commercial paper and lease treatment from a
valuation-date equity bridge. That batch left 11 drafts requiring review. The
November selected-field review is now applied with remaining source gaps explicit. No saved model changes. Local tests/build, 21 existing-data calculations and 36 normal browser
views pass; 6e2a6f8b passes all five source CI gates. M06-04/07 remain open;
no acceptance points are added.

The November 21 four-issuer check exercised the first-model API on a restored copy. No fresh preview yielded a calculated value. Use the remaining forecast and financing fields listed per issuer to complete M06-04, then run M06-07 against the reviewed basis. [Issuer inputs](../../data/reviews/issuer-workflow-verification-20261121.json)

- [x] M06-01 Repair sensitivity to reuse the canonical forecast/bridge behavior,
  preserve saved funding/terminal assumptions, and expose per-cell validity and
  method/version basis. Invalid convergence must not become zero terminal value.
- [x] M06-02 Verify sensitivity center equals the saved base with independent
  expected calculations. Cover missing versus zero, negative values, currency,
  funding overrides, terminal ROIC, shares and critical diagnostics.
- [x] M06-03 Audit supported FCFF, bank, distress, FCFE/DDM, scenario and reverse
  paths as separate method boundaries. Preserve finite-value/convergence gates,
  currency, input identity, optimistic versions and unchanged historical outputs.
- [x] M06-04 Reconciled four conditional equity bridges against independent calculations. Unresolved historical totals still withhold all four strict results. The installed owner has zero peer sets for these companies, and no US pricing workbook had verified publication by the cutoff. The saved-model comparison checks dated evidence and returns the exact workbook or peer-set version when eligible. [Issuer results and assumptions](../../data/reviews/issuer-valuation-scenarios-20261206.json) · [Peer provenance checks](../../backend/tests/test_saved_relative_inputs.py)
- [x] M06-05 Verify narrative -> assumption -> saved calculation -> sensitivity ->
  reverse -> memo/export traceability. Expose formulas, dates, claim type and
  uncertainty. Keep unsaved edits and stored calculations distinct.
- [x] M06-06 Restrict experimental/legacy custom-options and unsupported specialized
  analyses in the normal product; verify compatibility routes separately if retained.
  No unvalidated method may appear as a certified number or trade instruction.
- [x] M06-07 Independently reconciled the four calculations and checked ownership, the 42 wire contracts, PostgreSQL concurrent saves and a strict and conditional workflow in signed-in Firefox. Each issuer used a public original, eight explicit scenario inputs and a disposable model. All four saved versions reopened and exported the previewed assumptions. [Independent calculations](../../data/reviews/issuer-valuation-scenarios-20261206.json) · [Browser and concurrency evidence](../../data/reviews/valuation-ui-verification-20261206.json)

Gate: supported valuation methods agree across services and panels for the same
saved basis; unsupported inputs/methods withhold results with useful diagnostics.

## M07: correct portfolio history and performance

Owners: portfolio valuation, transaction replay, snapshots, readiness and risk;
[Workstream W3](../workstreams/plan.md#7-w3-historical-positions-cash-and-portfolio-proof).

- [x] M07-01 Replay dated transactions/cash into historical positions instead of
  applying today's holdings to older dates. Cover purchases, sales, deposits,
  withdrawals, fees, partial history and zero holdings without retroactive guessing.
- [x] M07-02 Define corporate-action/dividend/adjusted-price handling for supported
  return modes. Keep the confirmed price-only AAPL/GOOGL assumptions explicit;
  do not silently relabel them as broker history or total return.
- [x] M07-03 Version replay provenance/coverage in new snapshots, keep legacy
  snapshots visibly unverified for replay, and enforce owner/as-of price and FX scope.
- [x] M07-04 Reconcile cash, position, price and FX contributions; TWR/MWR,
  dimensions, benchmark opportunity cost and residuals must agree with independent
  reference cases. Missing aligned history must reduce availability/confidence.
- [x] M07-05 Under the approved research/demo profile, verify marginal/component
  risk and valuation-gap availability against existing dated inputs; expose missing
  series, freshness and reviewed-model coverage. Original complete-series/model
  proof remains unperformed. Never present a valuation gap as an annualized forecast.
- [ ] M07-06 Finish the genuine-input readiness checklist and a real multi-currency
  manual smoke using sourced history and reviewed user activity. The existing assumed
  AAPL/GOOGL case is useful separate evidence, not a replacement for that proof.
- [x] M07-07 Exercise import preview/hash/atomic apply, duplicate/conflict handling,
  historical-date selection, corrections and browser states on disposable fixtures.

Research/demo gate: present and historical example views reconcile to their dated,
labeled inputs or disclose missing coverage. Genuine-input and multi-currency proof
remain outside v1 under the explicit scope revision; existing records are preserved.

The [November 19 USD sample reconciliation](../archive/checkpoints/2026/integration-review-2026-11-19.md) checked both stored snapshots against the ledger, original quote references and period attribution. Genuine multi-currency verification remains outside v1. These example snapshots had no configured benchmark.

The December 6 packaged app reproduced the December 4 close on a copy of the actual sample. It checked source dates, saved and replayed values, both November-to-Friday returns, duplicate handling and risk across missing sessions. The installed import created four prices in run 297. A duplicate preview skipped all four. The new Friday snapshot 25 and earlier snapshots 23 and 24 passed 787 independent comparisons. [Friday workflow](../../data/reviews/example-portfolio-ui-20261206.json) · [Packaged release](../../data/reviews/portfolio-release-20261206.json)

October 18 [existing-example verification](../archive/checkpoints/2026/us-financial-and-ai-review-2026-10-18.md)
passes 64 independent arithmetic checks and six current/historical desktop/mobile
views. The discovered attribution-table keyboard defect is fixed and verified.
Partial risk, provisional legacy returns, unavailable DCF gaps and an unconfigured
benchmark stay visible. M07-06 remains outside demo scope. The financial worker’s first unattended receipt is tracked separately under M05-08. The December exercise uses the existing USD ledger and preserves the two November captures. [Independent portfolio reconciliation](../../data/reviews/example-portfolio-reconciliation-20261206.json)

## M08: connected daily research and review

The December 6 candidate reconciles a failed source attempt with a later matching success. The queue preserves ambiguous retries, honors owner scope and retains original processing history. Five repeated reads of the sample produced the same order. The installed sample had zero outstanding source failures. [Measured queues and isolated retry cases](../../data/reviews/research-queue-recovery-20261206.json)

The [company chart and thesis pin workflow](../user-guide.md#inspect-a-price-move-and-pin-a-thesis-note) adds a second entry into the review loop. The dated [runtime and browser checks](../current-state.md#dated-validation) support this feature. M07 remains a prerequisite. User research sessions are recorded in the [post-build study](product-roadmap.md#after-the-full-product-is-built).

Owners: Daily Brief, private-source comparison, analyst receipts, evidence/AI;
[Workstream W1](../workstreams/plan.md#5-w1-reviewed-private-evidence-in-daily-brief).

- [x] M08-01 Distinguish same/unknown/incompatible period, currency and economic
  scope in comparisons. Copied content and opposing arrows cannot certify a
  contradiction. Version semantics without rewriting historical analyst receipts.
- [x] M08-02 Include bounded owner-scoped private evidence and current analyst
  dispositions in manual and scheduled deterministic brief snapshots. Retain exact
  source/hash/receipt IDs, exclusions and freshness; isolate pending findings.
- [x] M08-03 Connect event -> evidence -> held company -> thesis review -> relevant
  valuation field -> next review action. Preserve source access and stale-review
  guards. A suggested field link never approves or changes its numeric assumption.
- [x] M08-04 Build a reviewed AI evaluation set with unsupported claims, numeric
  errors, contradictory periods and source-text prompt injection. Report citation
  validity and interpretation quality separately; exact quotes do not prove meaning.
- [x] M08-05 Verify explicit consent, model/prompt/input/source provenance, owner
  access and review approval for AI. Failed/pending/rejected output stays outside
  trusted search/brief evidence. No provider call during an ordinary read.
- [x] M08-06 Exercise scan timeouts, late responses, edits/archive/restore, duplicate
  sources, stale review receipts, source comparison and complete review history.
- [x] M08-07 Run the complete morning-review browser workflow with public genuine
  source evidence, and a due scheduler cycle with safe scoped test inputs.

Gate: a user can explain what changed, which evidence supports it and what needs
review from one repeatable workflow, without implying universal news/AI coverage.

October 18 [delegated review](../archive/checkpoints/2026/us-financial-and-ai-review-2026-10-18.md)
completes the selected six-response/four-fixture set: four constrained source
summaries are accepted, unsupported regional-to-company valuation directions are
rejected, and one blocked period comparison stays blocked. All four adversarial
fixture interpretations are rejected despite valid citations. Original packet and
human verdict fields remain unchanged. M08-04 is verified under delegated review;
this is neither independent human certification nor statistical model-accuracy or
future prompt-injection proof. The December production candidate used a dated Apple filing, an exact closing price and a labeled Sample thesis. A proposed $1 million debt change created one model version only after confirmation. The installed M07 sample and both earlier decisions retained their original basis.

November 4 [independent completion](../archive/checkpoints/2026/independent-completion-2026-11-04.md)
adds public briefing counts/windows/exclusions, dashboard source parity and
persisted owner/provider/action grant/refusal/revocation management. Existing
per-action acknowledgement, provenance and review gates remain. Manual refresh is
deterministic; historical snapshots and AI outputs are not rewritten or granted
permission retrospectively. Source tests do not supply actual-use days or change
the cumulative acceptance points; broader evidence/interpretation gates remain.

## M09: complete browser workflows and responsiveness

Owners: every active route in [route inventory](../route-inventory.md), domain UI,
transport/state helpers and query-budget tests.

- [x] M09-01 Audit every active route/control against actual endpoints and source
  status. Complete the intended path or visibly retire an unsupported surface.
  Do not create fake demo results to make a route appear complete.
- [x] M09-02 Verify loading, empty, unavailable, stale, partial, not-configured,
  Mock Data and success states where applicable, including expired/foreign sessions.
- [x] M09-03 Test save/retry/navigation/delayed-response races with behavior-based
  browser/component checks for the extracted forms. Preserve edits and saved confirmations.
- [x] M09-04 Inspect desktop/mobile, keyboard focus, labels, contrast, table overflow
  and charts with source/date/units. Cover adverse states as well as the populated page.
- [x] M09-05 Measure warm/cold route, query/row, browser-interaction and idle resource
  budgets on a recorded dataset/hardware profile. Set thresholds from the measured
  baseline, then repair the measured slowest paths without a cross-user data cache.
- [x] M09-06 Verify read-only previews, bounded exports/imports, source links and
  useful recovery paths. A build is not browser proof and a fast response is not
  a guarantee that the rendered workflow is responsive.
- [x] M09-07 Run the complete isolated production browser matrix and full source/
  type/contract suites after integration; record screenshot/trace and source identity.
  October 24 CI on 6e2a6f8b passes all five gates on PR and push runs: 64 browser
  workflows, 1,766 backend tests, 309 frontend tests and six separate PostgreSQL
  checks. The [UI/financing checkpoint](../archive/checkpoints/2026/m05-m06-ui-and-financing-2026-10-24.md)
  records these results and the then-pending normal-data browser check, completed by
  the [November audit](../archive/checkpoints/2026/valuation-review-and-browser-audit-2026-11-02.md)
  and [release follow-up](../archive/checkpoints/2026/release-publication-and-financial-followup-2026-11-02.md).
  The December 7 candidate passed 112 ordinary browser workflows and three separately enabled recovery workflows. On the rebuilt frontend, all 65 affected cases and 360 contrast measurements passed. The run exercised 52 routes at both widths using isolated Mock Data. All 2,471 collected backend cases are accounted for across their applicable environments. [Browser matrix](../../data/reviews/production-browser-matrix-20261206.json) · [Backend checks](../../data/reviews/backend-integration-20261206.json) · [Source and timings](../../data/reviews/integrated-source-performance-20261206.json)

Gate: all scoped workflows are usable and truthful across supported viewports,
with measured performance and no unresolved release-blocking regression.

## M10: accepted local research/demo release

Owners: coordinated release lane, current-state/handoff/ledger and operations runbook.

The November 18 check restored a current-format backup. The December 7 expansion separately upgraded a populated backup through six migrations. Older guarded migrations and encrypted off-device recovery still need independent evidence. The December 6 input freeze covers four issuers’ SEC data, debt holds and price references, plus the Apple research decision. A same-cluster PostgreSQL image upgrade, rollback and reactivation preserved 111 tables and the original PDF on an isolated fixture. The installed switch preserved the original data and service identities. [Reviewed inputs](../../data/reviews/local-research-inputs-20261206.sha256) · [Database rehearsal](../../data/reviews/production-browser-matrix-20261206.json) · [Installed postcheck](../../data/reviews/integrated-installed-preservation-20261207T072013Z-57757.json) · [Resource sample](../../data/reviews/integrated-installed-resources-20261207.json)

- [x] M10-01 Freeze reviewed source/dependency identity and rerun clean builds,
  full source/type/contract suites, migrations, dependency scans and browser gates.
  Resolve blockers; do not delete failing tests or relabel failures as deferred.
  [November 4 source proof](../archive/checkpoints/2026/independent-completion-2026-11-04.md)
  records all five remote gates, locked builds and preserved installed source.
  This technical source freeze does not certify missing financial inputs.
- [x] M10-02 Verified a fresh PostgreSQL installation and an isolated upgrade of the populated expansion backup from `x6x6x6x6x6x6` to `ad04jobcount`. The original 6,681 rows across 110 tables and the 1,858,048-byte PDF matched their fingerprints. The December 10 recheck used the original before-and-after inventories. [Fresh install](../archive/checkpoints/2026/architecture-and-completion-2026-10-10.md#verification) · [Populated upgrade and version limits](../../data/reviews/populated-legacy-upgrade-20261210.json)
- [x] M10-03 Deploy the reviewed local release with a verified backup, confirm
  localhost-only bindings/auth, provider settings, explicit worker states and
  source/image identity. Keep a documented rollback path without destructive reset.
  [November 4 release proof](../archive/checkpoints/2026/independent-completion-2026-11-04.md)
  verifies installed source, final review backup, unchanged settings/data and worker states.
- [x] M10-04 Verified startup and restart on the existing installation and exercised worker interruption, provider timeout and explicit retry on the qualified image. [Live checks](../../data/reviews/integrated-installed-preservation-20261207T072013Z-57757.json) · [Failure and retry evidence](../../data/reviews/backend-integration-20261206.json). The five days of actual research moved to the [post-build study](product-roadmap.md#after-the-full-product-is-built).
- [ ] M10-05 Encrypted off-device recovery remains deferred under the local release scope. The installed resource check covered database growth, idle load, service identity and sanitized failure counts. [Installed measurements](../../data/reviews/integrated-installed-resources-20261207.json) · [Retention and maintenance](../operations.md#essential-retention-policy)
- [x] M10-06 Reconciled the installed checks, feature register, limitations and handoff on December 7. The signed-in app reopened the portfolio periods, Apple financial review, valuation memo and stored filing page. The five-day study and the outstanding recovery rehearsals retain their documented deferrals. [Installed browser evidence](../../data/reviews/integrated-installed-browser-20261207.json) · [Feature register](feature-register.md) · [Limitations](../limitations.md)
- [x] M10-07 On December 7 the user selected **Accept the local demo** for the installed four-company financials, assumption-based valuations, example portfolio and saved research. The five-day personal study follows release acceptance. [Acceptance decision](review-decisions.md#current-scope) · [Installed financial update](../../data/reviews/financial-revision-installed-20261207.json) · [Signed-in verification](../../data/reviews/financial-revision-installed-browser-20261207.json)

Gate: all earlier milestones remain valid under the approved scope revision, the
user accepts the local research/demo workflow, and release verification evidence and
explicit recovery deferrals are recorded. This does not certify a daily-driver or
real portfolio release. Future enhancements and public deployment need new scope.
