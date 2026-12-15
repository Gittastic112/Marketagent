# Workflow implementation reference

Detailed source behavior supporting the [architecture](../architecture.md).
Use the [code map](../code-map.md) for owners and tests and the
[limitation ledger](../limitations.md) for trust boundaries.
Historical validation remains dated in [Current State](../current-state.md).

## Public briefing selection

Manual refresh, ordinary reads and scheduled briefs use deterministic evidence
assembly. The dashboard explicitly loads linked document/source metadata without
source bodies. New public coverage records capture the collection-time window,
eligible/included/excluded counts, caps and reasons for events, failed runs and
derived inspection actions. Dashboard preview and saved-brief selection have
different declared limits. Counts do not certify provider completeness, source
accuracy or interpretation; historical JSON without counts remains unknown and
unchanged. Private reviewed/pending snapshots retain their separate provenance.

## Dated research on a laptop

When no source is specified, the [research desk](../../frontend/components/research/research-desk.tsx) takes the first filtered item. The [evidence list](../../backend/app/services/workspace_evidence.py) orders changes first, then observation time and key. Check the period on the source itself. Observation order does not rank the materiality of a change to a thesis.

Open **Today → Research workspace**. Choose a company, date and optional portfolio. Apply resets the issuer-dependent source and model selection. The breadcrumb keeps the originating Today filters. Times are UTC. Historical eligibility requires the item to have been stored by the cutoff. A financial concept can have its own filed date. A missing publication date is unavailable in historical views. Catalog labels are current. A reference withheld for its date or ownership cannot be restored by editing the link.

1. Filter to **Changed figures**. A difference is a reason to inspect the two records. Compare periods, units and reporting scope before interpreting it. **Inspect source** opens the same evidence panel from the workspace, reviewed financial evidence, chart sources, price-pin decisions and note citations. Use Escape to return focus. Full-page evidence opens in a separate tab. Uploaded PDF references show a page and passage when available.
2. Choose a saved version. Compare it with the prior version in that model and scenario. **All saved inputs** shows missing values and units. Expand precision for the stored values. The browser remembers that display choice separately for the user. The table uses the valuation comparison fields and required-input rules.
3. Start from a thesis or write a working assumption. **Keep a draft in this tab** is optional. It keeps private text in session storage for the same owner and research inputs. Reload and choose **Restore tab draft** to continue. Saving or removing the tab copy clears that draft. Explicitly keep it or propose a revision. Record judgment, portfolio implications and the next test. Choose contrary evidence if available. **Preview note** rebuilds citations and changed inputs. **Save dated note** records a separate edition. It cannot approve a filing, update the model or edit a thesis. Check the model editor separately for a real valuation change.
4. Open a saved edition under **Saved notes**. The earlier text and evidence summary stay frozen. The link keeps the selected research date. **Revisit saved notes** compares both cited sources, the selected version of the same model and the selected portfolio against each saved edition. Read the reason and next test. Open the original note alongside the current evidence. A source outside the displayed results is unavailable in this view. That alone cannot establish a correction. Repeating the preview and save creates a new edition. An interrupted confirmation can be retried with its original request ID. A note with private or restricted references stays local. CSV export rechecks eligible SEC references and escapes formula-leading cells.
5. **Optional research study** starts only with consent. Choose personal, assisted or historical/test replay. Choose **Mark first material issue** when you spot one. Record the outcome, misses, interruptions, repeated decisions and any defect. **View local study** shows remaining tasks and days under **Research week**. Only completed personal tasks submitted on distinct UTC dates count toward the five days. The opt-in timer can resume in the same tab on matching inputs for up to 24 hours. Returning to a changed input set requires a new measurement. Compare identical task, mode and input fingerprints. The median uses completed attempts only. The miss count includes blocked attempts. Keep personal days separate from replay and assistance. The study stores no captured typing or note text. [Measurement procedure](../execution-runbook.md#verify-the-laptop-workspace)

## Case revisions

The authenticated `/cases` collection creates a private idea with a UUID retry key. The observed date belongs to the idea. The system records actual save time separately. Open an idea by its ID, attach a listing once if needed, then POST an action with the displayed revision to `/cases/{id}/preview`. Confirm the same action with its fingerprint and a unique request ID at `/cases/{id}/confirm`. Each save appends a revision. A changed input or conflicting edit requires a new preview. Retrying an accepted request returns current history.

The latest decision supplies the research state. Linked evidence and actual portfolio holdings have separate labels. Watch, investigate and thesis supported require a test and a date. Today derives one due entry per case at the UTC date boundary. Reads never enroll an issuer, alter a ledger, promote a source or schedule an external request.

The signed-in owner can reopen an exact revision with `GET /cases/{key}/decisions/{revision}/export`. The [memo](../research/decision-memo.md#saved-case-and-private-export) explains version integrity and export exclusions.

### Local claim checks

A local watch pins the claim revision, company identity, reporting date, scope, metric definition, threshold and deadline. Opening Today or the case compares stored, accessible evidence. The case never grants a new external permission. A separately authorized held-company SEC check continues under its own identity and schedule. Manage or revoke that consent under Earnings. A case watch can be revoked independently. A sleeping or offline laptop cannot establish continuous coverage. Refresh source status after reconnecting. Opening a case rechecks stored evidence without creating another receipt.

Use a dated filing after the prediction with matching concept, basis, dimensions, issuer, scale, currency, consolidation and duration. Annual and quarterly spans allow fiscal-calendar variation up to eight days. Incompatible periods stay excluded. A changed passage, amended figure or non-reliance state can reopen a test. Review actions append a reason and the observed edition. The same edition after acknowledgement stays quiet. The last saved decision, approved inputs and portfolio remain separate.

### Measuring a case

Forecast scores compare the original claim target to the first comparable formal result stored for its watched reporting date. The horizon runs from the recorded claim to period end. The deadline limits eligible publication and observation. First eligible values survive later corrections when their original disclosure or review receipt is retained. A replacement without retained provenance cannot reconstruct the missing edition. A user-defined range counts as covered when it includes the actual. Absolute errors compare against repeating the disclosed baseline. Do not pool monetary errors across currencies. One period and economic definition counts once in a case. Unknown and withdrawn results cannot qualify as successes.

Each checkpoint refers to a decision. It can freeze the observations known through the selected day, with the actual recording time kept separately. Performance uses the supplied period and currency. Gross change equals closing value less opening value and net contributions plus separately paid income. Subtract costs for net change. A return needs zero intervening flows here. Relative points need a named compatible benchmark supplied by the user. Unexplained price movement excludes contributions and subtracts the supplied operating and repricing effects. All values are user assumptions. Use Portfolio for recorded time-weighted returns.

Relevance uses the [later-day protocol](../roadmaps/delivery.md#later-day-ranking-protocol). In Daily Brief, a voluntary rating change, source flag or withdrawal is counted once per reviewed top-five placement. These descriptive counts are separate from fully judged comparisons. Explicitly excluding an assisted trial removes its linked judgments from the comparison and training. Standard order stays available. No checkpoint or forecast score trains this model.

## Decision journal

[Company → Thesis → Decision journal](../user-guide.md#from-an-idea-to-a-decision) opens the company’s [Decision Intelligence page](../../frontend/app/companies/[id]/decisions/page.tsx). The three forms save separately. Variant Perception records a comparison of views. Evidence Ledger records an observation and its effect. Decision Log records the signed-in user’s conclusion.

- The [server action](../../frontend/app/actions/research.ts) posts to `POST /api/decisions`. The [create contract](../../backend/app/schemas/research.py) accepts company ID, decision type, rationale, optional price, emotional state and alternatives. Effect and decision require a deliberate selection. The optional price has no currency field.
- The [router](../../backend/app/api/routers/decisions.py) passes the validated payload to the [service](../../backend/app/services/forecast_learning_engine.py). Additional columns in the [journal model](../../backend/app/models/decision_journal.py) can represent richer context. The ordinary form and create contract do not populate a complete thesis, quote, evidence, portfolio and valuation snapshot. Preserve these details in a dated rationale where needed.
- The signed-in owner can submit `POST /api/decisions/{decision_id}/review`. The service locks the decision and returns a conflict if a review already exists. Review flags cover mistaken assumptions, unavailable or misinterpreted information, valuation, thesis, timing and sizing. This action neither posts a portfolio transaction nor retrains the relevance model.
- A [workspace note](#dated-research-on-a-laptop), a [price pin](#company-price-history-and-thesis-pins), a [financial review](#review-and-promotion) and an [earnings draft](#quarterly-monitoring) each retain their own scope. The [journal browser test](../../frontend/e2e/decision-journal.spec.ts) exercises the current workflow with Mock Data.

## Check the local release

Open **Data Health → Release checks** on the laptop. Recheck connection reads the release, schema, worker timestamps and an owned saved model through the signed-in frontend. The last good time is local to this tab. A failed request clears the current result. Sign in again if prompted. For a mismatch, keep the operator's current versions in place and [check the release](../operations.md#check-a-release-before-switching).

In **Historical NFCI review**, open the original run. A later successful request can establish provider access. It cannot recreate missing pairs of retained and incoming values. Compare the row evidence with the dated vintage before clearing anything. The panel counts pending observations across accessible receipts and links the ten most recent affected runs.

Expand **Source deadlines and recovery** for recent owned jobs. A queued automatic retry starts its deadline at the scheduled retry time. A missing worker still needs attention. The ten-minute deadline and 36-hour stale threshold are display rules. Check the individual source date before relying on a value. Only the latest eligible company run offers a scoped manual retry. The server deduplicates that request. A disabled brief schedule is separate from worker health.

**Recovery drill and diagnostic export** reads a [redacted operator report](../operations.md#record-a-local-switch) on your laptop. It never starts a switch. Export shares status, timing, a support ID, worker checks and any loaded group counts and recorded steps. Keep the original inventory and journal private.

## Personal relevance and search

**Daily Brief → Your research priorities** and linked Alerts use the same event ID. The alert that still needs a response is separate from the last deliberate rating. Useful and not useful are the only training labels. Wrong source, duplicate and false positive are correction flags. Undo withdraws a judgment. Reset starts a new training window and preserves the prior records. A new relevance rating never approves financial evidence.

The first eligible comparison per UTC day stays available for seven days in its original portfolio view, even after the brief advances. The app shows one remaining item at a time in its frozen random order. **Show all and edit ratings** reopens earlier answers. A changed headline, issuer, priority, source link, mock classification, ownership scope or reset can invalidate the set. There is no implicit rating when time runs out.

The app stores displayed IDs and ordering locally on render. Read the standard, type and model positions side by side. Training uses up to 500 distinct current decisions per cohort over 180 days. Event families in the candidate set are excluded from fitting. Source metadata and explicitly labeled examples identify Mock Data. Only complete later judgments from a randomized comparison count toward the [opt-in rule](../roadmaps/delivery.md#later-day-ranking-protocol). The comparison freezes candidate IDs, protection tiers, model, cutoff, display order, training count and movement reasons. It samples the union of three top fives and up to two other items. An incomplete set, repeated family or an expired seven-day comparison contributes no score. Intervals resample blocks of five judged days. Restore standard order at any time.

**Search → Search exact source passages** keeps the supplied edition, owner, page and date constraints. A lexical miss and opt-in allow a short list of equivalent phrases first, then bounded local text similarity. Results show literal terms, exact quote, date, offsets and page when known. A suggestion requires reading the passage. No matching evidence means no result in that selected scope.

## Quarterly monitoring

Open **Daily Brief → Earnings monitor** and expand a holding. Link existing SEC quarterly filings without contacting a provider. Check the filing timeline, set an expected filing date if known and use **Queue SEC check** for a one-time request on the existing source worker. Refresh status to inspect the result. The user needs a matched holding, CIK, active SEC source, configured identity and reviewed US calendar. Only the issuer identifier, document address and required public-provider request details leave the app. A manual check does not opt you into a schedule.

**Optional automation per issuer.** The app can save a private draft on a complete check with new evidence, check the SEC automatically, or do both. Settings are versioned per owner and company. A successful manual check for the same issuer identity unlocks recurrence. The existing source worker runs after 7 am New York time on supported trading days while the company remains held. A completed check from that window already counts. The worker skips expired queued sessions. Calendar, configuration, holding and consent are checked again before scheduled access. A stopped request already in flight may finish.

After a temporary failure without saved parts, the worker can retry once on the same session after 30 minutes. A partial result, interruption or exhausted retry needs a successful manual check before resuming. A different issuer identity needs fresh confirmation. Review **Processing Runs** for the attempt and **Refresh status** to check the next time. A stopped worker or sleeping laptop can miss sessions. No backdated check is fabricated. Only a complete check with new tracked evidence can save an automatic draft. Reading, claim changes and promotion remain separate.

The [worker](../../backend/app/services/earnings_monitor.py) checks the latest eight eligible reports within 210 days. Truncation, a missing exhibit, conflicting figures, non-reliance or an unverified quarter needs attention. The [parser](../../backend/app/services/earnings_sources.py) keeps a link, digest, accession, part and source assertions. The expected date is an analyst assumption. A closed exchange defers checking. Check again after 15 minutes or after 30 minutes for recoverable transport failures. A successful check ages out after 36 hours. Older context stays visible.

For an 8-K with Item 2.02, a 99.1 label may be in a separate cell of the same exhibit row. Several links to one file are acceptable. Competing files or an unsafe address leave the source on hold. For supported comparative income statements in millions, the parser follows the dated column under the quarter heading even when the prior year comes first. It excludes year-to-date columns and adjusted results. A metric absent from the statement stays missing. Coverage of the checked documents does not guarantee every figure is available.

If an unreadable receipt later parses successfully from identical bytes at the same SEC address, the timeline keeps the original error and links both readings. Earlier cutoffs show the original attempt. The current claim and unresolved list use the corrected reading. An identical file adds no duplicate receipt.

When a file hash changes, the worker keeps the new receipt. If the accession, document, dates, extracted figures, gaps, guidance, reliance flags and other tracked fields match, **Filing timeline** links the repeat to the original reading. A repeat alone leaves the quarter, reading position and draft count unchanged. Processing Runs counts new receipts separately from repeated readings. New filings, amendments, warnings and corrections remain distinct even when the reported figures match.

Enter a GAAP metric, threshold in USD, direction, source requirement, one or two quarters, expiry and reason. Every quarter must meet the test. Examine evidence on both sides and the related model input before retaining, revising or retiring a rule. The review history is private. This does not edit the thesis or approve any fact. **Save earnings draft** records the current cutoff, sources, verdict, gaps and next expectation. The ten newest distinct drafts are shown. Expand **Repeated automatic drafts** under a saved draft to inspect older copies as originally recorded. Manual snapshots stay separate. A complete check with unchanged tracked results reuses the saved draft when its evidence, claim, reading state, expectation and verdict still match. **Mark earnings read** advances only the earnings reading position.

### Historical earnings packet

The [replay](../../backend/tests/test_earnings_monitor.py) covers Paragon 28, March 31, 2024. The independent labels below concern the four selected GAAP figures and their reliability. Values are USD thousands.

| Source and expected development | Revenue | Cost | Gross profit | Net income |
|---|---:|---:|---:|---:|
| May 8 [8-K](https://www.sec.gov/Archives/edgar/data/1531978/000119312524134185/d829713d8k.htm) and [earnings exhibit](https://www.sec.gov/Archives/edgar/data/1531978/000119312524134185/d829713dex991.htm), preliminary | 61,082 | 12,186 | 48,896 | −15,234 |
| May 8 [10-Q](https://www.sec.gov/Archives/edgar/data/1531978/000095017024055595/fna-20240331.htm), confirmed | 61,082 | 12,186 | 48,896 | −15,234 |
| Unchanged replay, no new receipt | Same | Same | Same | Same |
| July 30 [Item 4.02](https://www.sec.gov/Archives/edgar/data/1531978/000110465924084012/tm2420257d2_8k.htm), suspend reliance | Hold | Hold | Hold | Hold |
| August 8 [10-Q/A](https://www.sec.gov/Archives/edgar/data/1531978/000095017024093935/fna-20240331.htm), changed | 61,082 | 13,842 | 47,240 | −17,399 |

The figures, accession numbers and notice scope are transcribed from public evidence. The delivery order, HTML wrappers, account, simulated quiet check and failures are **Mock Data**. Both May 8 reports carry the same date. The replay does not establish their intraday order or comprehensive event recall.

## Read-loading and page composition

Company, portfolio, source and processing-run rows do not automatically load
their entire related graph. High-cardinality collections and backreferences use
lazy loading; a workflow explicitly eager-loads relationships it serializes or
uses after closing its session. Company exposure tags remain eager because the
company response includes them. Query-budget tests cover the common read paths.

Portfolio valuation selects the latest eligible price per security with a SQL
window, rather than materializing its whole price history. Historical risk still
loads the bounded series it needs. Provider health selects the latest run per
normalized status/provider and aggregates counts in SQL, retaining the last
success and consecutive-failure count without loading all historical run objects.
No cross-user response cache or stale-data substitution is introduced.

Data Health keeps request handling in its server loader and separates diagnostics,
provider status and processing tables. An explicitly selected audit starts alongside
the six regular reads; fast mode still skips all three optional audits. One pass
over the returned run window builds counters, type summaries and latest-by-source
indexes. Latest attempts use their timestamps, including timezone offsets. Totals
disclose the endpoint's latest-100-run scope. Failed envelopes remain visible and
cannot become healthy zero counts, successful empty lists or cached payloads.

The two portfolio list pages use a shared server-only loader with at most four
valuation requests in flight per page. Management no longer requests analytics
that it never renders. Failure envelopes and input order are retained; this bound
does not establish concurrent-user capacity or cache financial data.

The portfolio detail route first resolves the owned portfolio, then streams only
the selected server view: Overview, Performance & risk, Activity, or Data & setup.
Each view owns its requests and metadata handling. A legacy URL with only period
dates selects Performance; new period forms retain that tab explicitly. The
default Overview does not execute risk, attribution, readiness or setup queries.
Dashboard uses its single consolidated read; company editing mounts only the
selected record's form. Saved valuation refresh resets versioned form inputs
without remounting the workspace's save confirmation.

Risk comparison exposes each latest price date and age. Prices older than five
calendar days make the result partial and withhold the current DCF price gap;
historical risk can still be shown with the stale-price warning. This is not a
guarantee of live pricing or a realized total-return series.

Risk returns align both start and end dates. Missing FX never joins nonadjacent
observations into one return, and stale FX keeps coverage partial. Annualization
assumes 252 observed trading periods; exchange calendars are not verified. Both
portfolio valuation consumers compare the explicit saved cash-flow currency and
require finite output/quality values. Missing currencies and stale current prices
withhold comparison gaps without rewriting historical assumptions or outputs.

**Portfolio → Close** accepts a session, UTC cutoff and comparison basis. A blank cutoff uses the current clock. The [calculation](../../backend/app/services/portfolio_close.py) distinguishes the exchange close, source observation, fetch and ingestion. A date without a source timestamp can support only a provisional proposal. Unknown quotes, missing conversion rates, conflicting prices and future inputs cannot supply a close. Missing sessions cover the last ten reviewed sessions within the selected calendar year.

The waterfall starts with a replayable recorded close. It separates external flows, income, fees and taxes, market movement net of trades, and cash translation. Six-place postings round half up. The display reconciles cent rounding separately. A residual above one cent blocks reconciliation. Export the current JSON including source and FX IDs. Save with a reason to add a separate proposal, never to revise recorded performance. Repeated inputs return the same proposal. Repeating capture returns the original complete snapshot. A still-incomplete capture can receive its first complete values.

The comparison requires a selected benchmark, matching provider and currency, dates and comparable cash treatment. The scenario panel uses only a single eligible owned base FCFF output per holding with a consistent currency. The displayed modeled difference is separate from market value. Overlapping scenarios, sold positions and missing coverage add no modeled contribution.

Explicit dated portfolio reads and snapshot capture use `portfolio_replay` to
reconstruct recorded positions/cash and reconcile the full ledger to current
declared balances. Purchase-date FX preserves the remaining average cost basis.
Missing opening history and unsupported actions cannot become inferred activity.
Snapshot JSON retains a versioned activity hash and source IDs. Downstream
performance checks that hash against current dated records; corrections make old
results provisional, without rewriting them. Legacy/manual snapshots remain
unverified. Ordinary current-position views still expose declared User Assumptions.

The saved DCF relative-valuation workflow uses read-only
`GET /api/valuation/relative/assumptions/{assumption_id}/inputs` and
`POST /api/valuation/relative/assumptions/{assumption_id}/run`. Both resolve the
assumption through its owned model. The adapter owns the numeric mapping and
input provenance; the browser submits benchmark selection, explicit input-basis
confirmation, and the preview SHA-256, never replacement company financials.
The run rereads the saved inputs and rejects a changed hash before invoking the
existing relative engine. No extra assumption record or DCF run is created.
The direct custom-financial relative route retains its prior contract.

DCF implied pricing is separate from benchmark relative valuation. The pricing
service maps final DCF values and explicit saved denominators. Response schemas
provide the owned assumption context to a detached read-time reconciliation;
contextless reads suppress legacy ratios. The adapter replaces only structured
pricing diagnostics and returns formula/source/timestamp metadata, without
writing historical records or rerunning their DCF or quality score. Scenario
responses receive their transient scenario assumptions, not a different Base set.

Scenario generation dispatches through the owned model's engine and rejects stale
or invalid saved input sets. It remains a non-persisting calculation. The scenario
UI mounts on demand, isolates responses by model/input identity and timestamp,
and uses backend values and gaps instead of browser finance formulas. A shared
saved-output display helper gates currency, identity, diagnostics, stale state,
and finite values for the headline, supplementary, multi-method and scenario
cards. Historical scores are displayed as stored calculations, never synthesized.

## Document to intelligence

```mermaid
flowchart LR
    I["Source or upload"] --> RD["Raw document"]
    RD --> PR["Processing run"]
    PR --> E["Events and evidence"]
    E --> SC["Deterministic score"]
    SC --> AL["Alerts"]
    AL --> TH["Thesis impact and review"]
    TH --> DB["Daily brief"]
```

Every external action should create a processing run. Imported text and HTML are
untrusted. Exact locators are stored where available; unsupported historical
records must retain explicit fallback states.

## Company price history and thesis pins

A pin can lead to a dated decision on a specific private thesis assumption. The analyst chooses the original, optional financial revision, optional valuation version and rationale. Preview checks ownership and the actual evidence. Confirming records a single history entry for that submission. Subsequent price corrections preserve the observation originally pinned. [Step-by-step chart workflow](../user-guide.md#record-a-decision-on-a-stock-chart)

The [timeline service](../../backend/app/services/price_timeline.py) reads positive stored end-of-day prices for the selected company. A series groups one provider, source symbol, market, exchange, currency, adjustment basis and claim type. The default prefers factual data, then the series covering the most dates, then the most recent observation. Explicitly labeled Mock Data stays in its own series.

The service returns up to 365 distinct stored dates, with an optional inclusive end date. On comparable observations it computes `100 × (current close / previous close − 1)`. It marks an absolute change of at least 5%. Conflicting same-day closes break the comparison chain. Gaps over seven calendar days and unknown adjustment bases withhold a percentage. An unadjusted series can move mechanically after a split or distribution.

The service links company documents by publication date and linked events by event date. It retains the source date when material between two stored closes appears at the later point. The inspector separately shows material from the preceding comparable close date. A date-only SEC filing keeps its filing date. A publication can occur after trading. Up to 2,000 documents and 2,000 linked events are inspected for the window, with a limit indicator if exceeded. None of these matches establishes causation.

Saving a pin requires a thesis owned by the signed-in user for that company, the observed price ID and fingerprint, and a request UUID. A matching retry returns the saved pin. A changed price, conflicting close or reuse of the key for different content produces a conflict. The thesis holds the original observation and the note text. A chart point displays pins matching its current fingerprint. Open the saved pin from the thesis to see the original dated close beside the current same-date close. A correction leaves the note attached to the original fingerprint. [Request contracts](../../backend/app/schemas/price_timeline.py) · [Behavior tests](../../backend/tests/test_company_price_timeline.py) · [Browser workflow](../../frontend/e2e/price-timeline.spec.ts)

## Review inbox

Today starts at Needs review. Decisions groups verified pending statement and component matches by company. Select All records to inspect every original, or expand a group in place. Category and state badges count underlying records. The brief uses the same priority rules for its coverage universe. Holdings cards keep the compact record list.

- `GET /review-queue` accepts `view=decisions` or `view=records`. A page cursor binds the user, state, portfolio, category, issuer, page size, cutoff, evidence, active deferrals and ordering. Changing a filter starts a new read. Refresh the list after the server rejects a changed page. Without a view the legacy endpoint pages by date.
- Why here? shows the policy, priority reasons and explicitly linked metric versions. Conflicts, linked metrics, alerts, thesis impacts and pending source failures stay pinned. Ties rotate across issuers and categories. The oldest wait, holdings and stable IDs break ties. A routine group waiting seven days competes with individual work.
- Save position or defer for one to 168 hours with a reason. `POST /review-queue/activity` checks the owner sequence and visible item. A newer tab wins the first successful write. Resume or new evidence ends the deferral. The append-only log retains the prior disposition, policy version and order reasons. A deferral cannot hide an item or clear a review.
- Checked through is a local read cutoff. Source gaps links to missing matches, unresolved failed or partial attempts and up to ten explicitly skipped source runs from the previous week. Duplicate records skipped during successful imports are separate.

Open **Review source matches by company** on Today. The Decisions view for Needs review prepares a preview link for each non-deferred group across all pages of the active filter. Its signature binds the current reviewer, company, exact source state and up to 250 candidate IDs. A queue signature cannot confirm a review. A preview checks the evidence again and shows source samples, supporting component count and exclusions. Explicit confirmation rechecks the selection under a lock. A failure during confirmation requires checking the latest shared status before retrying.

On Financials, check retained sources and select up to 250 matches. The company’s `financial-statements/review-batch` GET issues a 15-minute check for the complete eligible set. POST to the child `preview` route to see exact IDs, up to three examples, exceptions and remaining matches. Confirmation posts the selection ticket to the parent route. Both checks bind the reviewer, issuer, action, evidence and rows. A changed row invalidates the ticket. The server repeats source checks under lock. The complete selection still supports the original direct API call. Only confirmed rows move to In progress. Promotion requires separate checks.

## Financials to valuation

On Financials, use the section links to move between the review queue, dated amounts and coverage. A numbered candidate link opens its exact row. A source visit records the row, group and year in browser navigation history. Back returns there when the row still belongs to that view. The current selection can span several pages. A change to year or group clears that selection. Confirming review and promoting a value remain separate operations.

### Financial evidence reads

`GET /api/companies/{company_id}/financial-statements/extracted/index` supplies the unpromoted candidate IDs, issuer, year, review state and version in display order. The existing `extracted` read accepts one to twelve distinct repeated `candidate_id` parameters for the visible page. Omitting the parameter retains the original full response for existing clients. A missing member rejects the entire page. The client verifies order, issuer, year, review state and each update time before showing evidence. Use **Retry this page** after a temporary failure. When a figure changes while loading, the app hides the affected page and disables promotion. Choose **Reload candidates** and inspect the current version. A change after inspection also blocks promotion at the server. Filtering and batch selection still cover the entire eligible set.

The [source facts router](../../backend/app/api/routers/source_facts.py) serves authenticated company evidence. The three reads have different time bases.

| GET under `/companies/{company_id}` | Scope |
|---|---|
| `/dated-inputs` | Required `valuation_date` and optional `knowledge` and `track`. Returns a checklist with original evidence, conflict reasons and a truncation flag. Available-by-date uses publication in New York. Latest recorded can include evidence published later. |
| `/source-facts` | Existing complete list of latest recorded revisions per fact, period type and end date. An optional `as_of` is the recording cutoff. |
| `/source-facts/history` | The same winners with matching source candidates, ordered by descending period end then revision ID. Default 25, maximum 100 per page. For the next page pass the returned timezone-aware `as_of`, `next_before_end` as `before_end` and `next_before_id` as `before_id`. A missing next ID ends the list. Restart to include new records. |

The [saved-model impact read](../../backend/app/api/routers/valuations.py) uses the authenticated owner's latest saved version. A historical version does not inherit its preview. The response distinguishes an explicit hold from a transport failure.

### Sourced valuation changes

On the latest model, open **Inspect filing and model inputs**. The owner-only `GET /valuation-models/{model_id}/input-review` resolves the latest eligible financial revisions. It can independently check the retained primary SEC filing for the matching issuer, accession, publication, report date, undimensioned instant, currency and cash amount. The source link opens the original fact. This evidence supplements the saved receipt. The historical extraction is never rewritten.

1. Review the basis and any missing context. The term-debt note checks current plus noncurrent maturities. Add paper and finance lease balances once for a carrying subtotal. Operating leases remain separate. The trade calculation uses receivables plus inventory less payables, with opposite signs for a balance change and cash effect. Neither subtotal can be selected as a complete model input.
2. Select only an eligible change. Operating models support starting revenue and cash. Financial-services models support net income. A cash-only scenario excludes separately reported investments. Resolve scope before deciding to save. The checklist routes each remaining claim or missing disclosure to the source or next check.
3. Preview via the existing `assumptions/preview` route with `selected_revisions`, the exact base ID and update time, and research date. The server derives amounts, isolates each driver with the remaining assumptions fixed and calculates the interaction residual. Cancel to discard it. Simultaneous assumption edits are rejected.
4. Enter a reason and explicitly save a new version. The existing assumptions endpoint verifies the evidence, base and preview hash under lock. A submission ID makes identical retries safe. Saved versions and reasons preserves the source revision and change breakdown. Historical navigation reads the stored output.

### Private evidence decisions

In Financials choose **Compare evidence and review history**. It loads on demand. Exceptions includes unverified observations, original and amended versions, and conflicts. Use statement and fiscal period to narrow it. All evidence keeps older versions accessible. Select a candidate and compare each alternative, including its accession, date, reporting units, context and linked source. A shared metric in a saved version identifies a dependency to inspect.

- **Work through exceptions** selects individual issues, open questions and changed decisions across the issuer. The last decision and the reason for a new check appear above the source. A changed source, extraction warning, locator, comparison record, policy or contributor to a supported accounting check can trigger a fresh look, even if the amount is unchanged. A receipt without the new comparison details remains in history and requires a fresh check. An unchanged retained item stays accessible under **Previously checked**.
- **Retain** records the reviewer’s decision on this specific evidence. **Propose replacement** requires another candidate for the same issuer, metric and fiscal period. **Leave unresolved** preserves an open question. **Reopen** adds a superseding record. These choices require a reason. Value review, correction and promotion are separate workflows.
- The authenticated company route `financial-statements/evidence-review` returns the current comparison on GET. POST checks the fingerprint under lock and appends an owner-specific decision. The child `{candidate_id}/history` endpoint optionally takes a timezone-aware `recorded_through`. It returns only decisions and their recorded facts as of that time. A link from a receipt opens the retained document, which should be checked against its recorded fingerprint.
- The receipt binds the candidate, document capture, locator, reported fields, peer evidence, policy and reviewer. An exact decision may be recognized on a repeat read. A later filing, new related record, change of scope, override or superseding decision requires fresh judgment. The historical shared status alone cannot supply a private receipt. Neither grouping nor arithmetic removes items from Today.
- Rule `filing-evidence-v1` compares issuer, namespace, concept, reporting basis, consolidation, dimensions, period type and dates, currency, unit and scale. Signed decimal value and reported decimals are checked separately. Missing context prevents a repeat classification. Within a matching filing context, the supported profit checks use explicit contributors, subtract signed tax expense and sum each contributor’s half-unit rounding allowance at its reported precision. The receipt comparison is separate from the legacy statement diagnostic.

### Review and promotion

The read-only financial review planner joins company-scoped periods, scalar
metrics, reviewed candidates and active source revisions. It never loads binary
document payloads or promotes evidence. Bounded source/candidate links and separate operating,
bank-equity and equity-cash-flow tracks guide the Fundamentals panel; traceability
counts do not certify completeness. The normalization route verifies that the
selected period belongs to the company before any write.

Macro canonical and compatibility routes share backend calculation services and
pure domain contracts. Compatibility calls verify company/model ownership and
do not persist inputs/results. Chronological consecutive observations, nullable
constant-factor slopes, per-factor segment coverage and incomplete scenario totals
cross the API unchanged; the frontend only formats results and validates forms.

```mermaid
flowchart LR
    F["Filing, XBRL, spreadsheet"] --> C["Extraction candidates"]
    C --> RV["User review"]
    RV --> N["Normalized financials"]
    N --> AS["Assumptions and provenance"]
    AS --> V["DCF, FCFE/DDM, relative, options"]
    V --> DG["Diagnostics and sensitivity"]
    DG --> M["Reviewable memo"]
```

Promotion is a trust boundary. Unreviewed candidates and AI suggestions must not
silently become valuation facts.

The separate source-to-draft path reads annual SEC candidates as **Source Summary**
suggestions, never as promoted company facts. A newer annual basis can populate
an owned draft; an existing reviewed annual basis is not mixed with differently
scaled SEC amounts. Sources retain candidate IDs, exact locators, dates, units and
review requirements. `valuation_input_units` converts explicit source units to
full currency amounts and full shares before derived inputs. Ambiguous or
cross-currency amounts remain unavailable; original values and conversion formulas
are retained. Forecast growth remains an Estimate. FRED DGS10 supplies an
explicitly reviewed USD rate proxy, not an INR rate; a mismatched stored quote
cannot silently supply the draft's comparison price. Promotion rechecks source,
benchmark, method and freshness signatures and applies model-specific review gates.

`valuation_source_refresh` owns a durable ProcessingRun queue. HTTP enqueues and
returns immediately; the separate worker fetches FRED/SEC/prices, records child
runs, then refreshes owned drafts while preserving edits. The December 6 installation adds the latest six eligible SEC annual filings or amendments, their acquisition counts, and five supporting tagged items for review. A revised candidate can reopen one financial checklist field while retaining the previous source. [Financials walkthrough](../user-guide.md#review-a-filing-and-valuation) · [Operating the worker](../operations.md#valuation-source-refresh)

Weekday 07:00 New York
execution is opt-in via local settings, once per local day, DST-aware and guarded
by a PostgreSQL advisory lock. Failures remain visible; interrupted jobs need an
explicit retry, and missed dates are not replayed. No external AI, source approval
or saved-model writes occur. Draft mutations lock/reload the persisted row before
their optimistic-version check. An owned queued job can be cancelled under the
same worker lock, retaining its audit record and unlocking draft editing; running
or completed jobs cannot be cancelled. This does not add a general-purpose job platform.

## AI claim to exact evidence

Evaluation v4 separates citation/policy pass status from bounded per-marker
literal review cues. The claim-review service compares numeric tokens, flags
multiple source periods and instruction/inference language, and exposes its
100-marker/100,000-character limit. Approval requires notes for flags or truncation;
it is still a human judgment. Citation changes reset existing approval and retain
its prior review receipt in evaluation metadata. Re-evaluation synchronizes the
blocked state without a provider request or bulk rewrite of historical output.

The Daily Brief research inbox has a separate private-source workflow:
`brief_sources` routes -> intake/extraction service -> owner-scoped source table
-> explicit disclosed AI scan -> structured findings and exact quote validation
-> links to existing valuation-draft controls. No draft values, holdings or thesis
notes are transmitted. Provider/model/input hash, source/page spans, failures and
review state remain inspectable. Invalid output is blocked, never replaced with
Mock Data. The source list excludes full text/PDF bytes; detail and binary routes
require ownership and use private/no-store responses. Normal reads do not scan.
The proxy permits 45 seconds only for explicit source scans; ordinary requests
retain their short timeout. Source parsing, AI orchestration and presentation
have separate owners. `brief_private_context` saves bounded owner-scoped evidence
in manual and scheduled deterministic briefs: ten companies, twenty distinct source
contents and thirty decisions, with exclusions and input hashes. Reviewed analyst
context requires current receipts and approved interpretations; other eligible
findings remain in a separate review queue. Saved context is immutable as generated,
including after later source lifecycle changes. This path never invokes external AI.

Private-source search filters stored title/text, company, format, scan state and
active/archived state before a bounded ID cursor page. Collections default to
active sources. Owner-only detail and PDF links still resolve archived evidence.
The lifecycle service owns version-checked archive/restore writes independently
of source content and AI review. Live scans block organization changes; expired
scans may be abandoned after two minutes. Scan publication/failure compares the
claimed start timestamp and lifecycle version, so late attempts cannot overwrite
a newer success or revive an archived/restored record. Failed provider attempts
remain in AI execution records, without guessing the latest output's identity.

`brief_source_triage` is a separate read-only comparison service. An authenticated
company-scoped GET examines at most the newest 50 active private sources, with
three bounded evidence queries, plus one latest-review query, and no original-body loads. It reconstructs constrained
findings from the linked output and exact-span receipts, excluding failed,
blocked, rejected, revision-required or mismatched output. Groups reference the
shared source findings instead of duplicating evidence for every field. Draft
links are rebuilt from the field catalog, not trusted from stored AI/UI strings.
Opposing increase/decrease suggestions across distinct content are review flags,
not verified contradictions. V2 uses literal quote labels for period, currency and
economic scope, exposing same/unknown/incompatible bases without inferring missing
labels. V1 analyst receipts remain readable but stale against V2. Exact text hashes prevent copied records from
becoming cross-content corroboration; Mock Data is opt-in and never compared
against non-mock evidence. Counts, exclusions, source dates, provenance and the
50-source window remain visible. The frontend owns filters/display only, clears
responses on scope changes or failures, and offers separate source/draft links.
This read model has no provider, approval, resolution or valuation-write path.
Following a draft link enters the existing draft workflow, which can initialize
a review-required draft if absent. No comparison suggestion is applied there.

`brief_comparison_reviews` owns the separate append-only analyst-decision workflow.
It recomputes a canonical company comparison hash, checks the displayed evidence
and expected scoped review version, then stores the selected group's evidence
and rationale. A user-row lock and unique scoped version prevent competing review
writes from silently replacing each other. History/detail are owner-scoped and
report whether the stored evidence basis still matches. They do not approve AI,
resolve semantic conflicts or update financial values. Changed sources can make
a receipt historical immediately after saving; receipts are not permanent truth.

Security boundary helpers have separate owners: frontend `request-security.ts`
checks trusted host/same-origin mutations, forwards only allowed headers and
bounds bodies; `local-login.ts` throttles attempts and compares hashed credentials.

PDF services delegate resource-heavy parsing, geometry and rendering to
`pdf_jobs.py` and a single-use `workers/pdf_parse_worker.py`. Linux child limits
bound CPU, memory and output; the parent bounds wall time and concurrency, strips
credentials, validates results and reaps failed children. This is resource isolation,
not a malware sandbox. `providers/safe_http.py` owns shared bounded HTTP responses
and DNS-pinned public downloads; fixed-host FRED/Gemini have explicit transport limits.
Backend `request_limits.py` bounds bodies before parsing; `rate_limits.py` applies
per-path defaults without relying on lazy router traversal. Public-source downloads
use `providers/safe_http.py` for validated pinned DNS, TLS and byte limits.
`sec_xbrl_ingestion.py` owns audited candidate-only intake for current and legacy
SEC routes. The legacy URL preserves its envelope but cannot write unreviewed
financial metrics. CSV readers reject ambiguous column shapes and values outside
stored decimal precision; import failures omit raw exceptions/database parameters.
Normal backend/workers are non-root; web/workers drop capabilities, prevent
privilege escalation and bound processes/memory. These are local hardening,
not a public-deployment authorization or comprehensive sandbox.

Company/portfolio research cards use one bounded SQL query over selected company
identities and latest stored annual Item 1 excerpts. Full document graphs are not
loaded. Missing business text stays unavailable. Comps navigation exposes the
existing owner-scoped peer workspace; it does not create a second calculation or
an unsupported automatic peer-data feed.

```mermaid
flowchart LR
    AO["Owned AI output"] --> SM["Declared source marker"]
    SM --> LM["Local lexical matcher"]
    LM --> SP["Bounded stored-text candidates"]
    SP --> HR["Human selects or edits"]
    HR --> XV["Exact span validator"]
    XV --> AG["Approval gate"]
```

The matcher is deterministic and local. It returns exact quotes and offsets,
not trusted citations. It never calls an external model, never mutates the AI
output, and cannot bypass validation or human review. Unsupported source types,
missing stored text, undeclared markers, and low-overlap candidates remain
explicit states.

## Unified stored-research search

```mermaid
flowchart LR
    Q["Authenticated query"] --> SH["Shared corpus"]
    Q --> OW["Owner-scoped corpus"]
    SH --> SE["Documents, events, narratives"]
    OW --> PR["Alerts, theses, decisions, valuations, research"]
    OW --> AR["Approved and unblocked AI output only"]
    SE --> BR["Bounded ranked results"]
    PR --> BR
    AR --> BR
```

`backend/app/services/evidence_search.py` owns search and ranking. PostgreSQL
uses full-text search; SQLite tests use bounded `ILIKE` matching. Narrative
records retain their existing shared scope and are labeled as interpretations.
Research sessions, user messages, and AI output are private and filtered through
the authenticated user. Assistant message bodies are not independently indexed;
their linked output becomes searchable only after the existing human-review and
blocking gates pass. Company filters exclude private research sessions because
those records have no company relationship rather than guessing one.

## FRED observation to Market Regime input

```mermaid
flowchart LR
    FI["Authenticated FRED import"] --> PR["Processing Run"]
    FI --> MS["Macro series with FRED URL"]
    MS --> MO["Dated macro observations"]
    MO --> PV["Read-only NFCI preview"]
    PV --> NC["Disclosed normalization Calculation"]
    NC --> RI["Idempotent linked regime input"]
    RI --> RS["Freshness-aware regime score"]
```

Import owns external network access and audit persistence. Preview and apply use
stored records only. The apply action never fetches FRED, and each automated
input retains the exact `macro_observation` record ID. Manual provider
declarations without a stored record remain Source Summaries.

## Damodaran data lifecycle

Runtime workbooks are mirrored under `data/damodaran/raw`. Implemented importers
validate exact contracts, hash source bytes, preserve changed versions, reactivate
known hashes, link typed rows to a dataset version, and expose only the active
version. Generic parsing is inventory, not application support.

The separate knowledge base preserves raw doctrine and source extraction under
its own `AGENTS.md` and audit process.
