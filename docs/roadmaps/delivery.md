# Delivery work items

[Roadmap and release gates](product-roadmap.md#immediate-delivery-order) · [Implementation and tests](../code-map.md#delivery-starting-points) · [Verification environments](../execution-runbook.md#choose-the-right-environment)

[S10–S17 cases](#investment-case-work) · [S1–S9 installed scope](#earlier-laptop-work) · [Ranking protocol](#later-day-ranking-protocol)

## Investment case work

**S10–S17.** Check [section evidence](../case-validation.md) for the current laptop workflow. Each section builds on its predecessor. Test the [user journey](../research/README.md), update affected references and record the result before advancing. Keep existing behavior at other widths. Phone-specific work is deferred.

## S10 First investment case

[Release gate](product-roadmap.md#immediate-delivery-order) · [Starting files and tests](../code-map.md#investment-case-starting-points)

| ID | Work | Backend and data | Laptop interface | Acceptance test |
|---|---|---|---|---|
| W10.1 | Capture an idea | Store an owner, original observation, date, origin and question. Allow a missing company at capture. Distinguish issuer from listing and scope optional portfolio links by owner. | New idea and Resume case from Today. Offer possible duplicates and an existing research list. Show the question before the evidence list. | Capture without a ticker or holding. Retain separate ideas for two listings. No cross-user disclosure or provider call. |
| W10.2 | Triage and resume | Separate research status, evidence condition and actual ownership. Save pass reason, watch test or next investigation and check date. Prefer explicit source links, then material open questions. | Label review tasks clearly. Show case, reason and next action. Remove Supports and Hold defaults and require deliberate choices at submission. | Replay 292 financial, three thesis and one alert record. An unrelated old backfill cannot displace an open test. A direct historical link must still win. |
| W10.3 | Save and revisit | Validate linked sources and versions at confirmation. Record an immutable first decision and append corrections. Deduplicate lost retries and date-based reopenings. | Preview the question, evidence on each side, known gaps, choice and review date. Resume with the old reasoning next to the change. | Test a pass, watch, missed response, changed evidence in another tab, overdue date and restart. Preserve existing journal and ledger rows. |

**Finish this section.** Document case states, capture, corrections and the legacy journal. Run the [first-case scenarios](../execution-runbook.md#verify-an-investment-case).

## S11 Claims and evidence

[Release gate](product-roadmap.md#immediate-delivery-order) · [Starting files and tests](../code-map.md#investment-case-starting-points)

| ID | Work | Backend and data | Laptop interface | Acceptance test |
|---|---|---|---|---|
| W11.1 | Explain the business | Link revenue, cost, reinvestment and competitive drivers to issuer and segment history with exact units. Store comparable peer choices and exclusions. | Show a short business explanation, relevant measures, an appropriate comparison period and gaps. | Reject incompatible periods, missing provenance and silent unit conversions. Handle an issuer with no suitable peer. |
| W11.2 | Define a test | Version a claim, prediction, measurement, baseline, expiry, disconfirming condition and link to a model driver. Keep original tests after revisions. | Show my view, what the price implies, alternatives and what could change my mind. Label inferred expectations. | Differentiate a missed forecast from a falsified claim. Keep absent guidance or consensus unavailable. |
| W11.3 | Connect both sides | Track exact editions and public and observed times. Group dependent copies while retaining all sources. Recheck changed passages even with unchanged amounts. | Attach supporting, contrary or inconclusive evidence. Inspect a passage and return to the claim. | Test a copied story, amended footnote, private upload, future publication, missing evidence and a changed source shared by two claims. |

**Finish this section.** Add a worked claim with two sides, time cutoffs and source corrections to the research guide. Verify keyboard return from the evidence panel.

## S12 Financial review reuse

[Release gate](product-roadmap.md#immediate-delivery-order) · [Starting files and tests](../code-map.md#investment-case-starting-points)

| ID | Work | Backend and data | Laptop interface | Acceptance test |
|---|---|---|---|---|
| W12.1 | Remember the basis | Key review history by issuer, period, scope, field, currency, scale, source revision, dependencies and reviewer. Keep original receipt and promotion separate. | Show the previous disposition, rationale and exact missing component. | Test unchanged import, different units, corrected period, currency and ownership. Missing and sourced zero must remain distinct. |
| W12.2 | Explain the consequence | Map changed dependencies to calculations and case claims. Retain new bytes when tracked fields repeat. Flag changed text and an unknown impact explicitly. | Prioritize exceptions by consequence. Show affected versions, range where supported and the original disclosure. | On an isolated copy compare the filing replay with its 757 original rows. Preserve all 35 exceptions. Change one note without changing the amount. |
| W12.3 | Resolve deliberately | Revalidate the proposed batch and permissions at confirmation. Keep review, promotion and conditional estimates distinct. | Open the exact row and return. Offer a separate conditional preview when a balance cannot be reconciled. | Rehearse the saved cash discrepancy, a stale batch and an amendment after cutoff. One relevant change creates one actionable review per affected issue. |

**Finish this section.** Update the financial review policy and user guide. Report effort and errors alongside grouping counts on equivalent input sets.

## S13 Forecasts and valuation

[Release gate](product-roadmap.md#immediate-delivery-order) · [Starting files and tests](../code-map.md#investment-case-starting-points)

| ID | Work | Backend and data | Laptop interface | Acceptance test |
|---|---|---|---|---|
| W13.1 | Read the price | Bind a dated quote, share class and basis to a reverse calculation. Retain fixed assumptions, alternative solutions and any failure to solve. | Compare implied results, guidance, dated licensed estimates if present and user assumptions in separate columns. | Reject stale, split-incompatible or ambiguous quotes. No solution and missing external forecasts are valid outcomes. |
| W13.2 | Forecast drivers | Link operating assumptions to revenue, costs, tax, reinvestment and dilution. Version central, stress and favorable paths. | Explain changes from history and connect each driver to its evidence and next test. Keep suggestions editable. | Change one driver and trace affected years. Reconcile investment and growth. Do not double count working capital or leases. |
| W13.3 | Stress the range | Use supported methods, dated peer comparisons and a consistent equity bridge. Include financing pressure, terminal assumptions and break-even inputs. | Show sources, major sensitivities, a plausible failure path and conditional alternatives side by side. | Test invalid terminal assumptions, distress, partial debt, unsupported methodology and a conflicting price. A conditional preview cannot replace the saved case. |

**Finish this section.** Record calculation methods, tests and unsupported cases in valuation reference. Verify an independent calculation and the model change history.

## S14 Portfolio alternatives

[Release gate](product-roadmap.md#immediate-delivery-order) · [Starting files and tests](../code-map.md#investment-case-starting-points)

| ID | Work | Backend and data | Laptop interface | Acceptance test |
|---|---|---|---|---|
| W14.1 | Define objectives | Version optional horizon, currency, benchmark, liquidity and exposure limits per portfolio. Preserve effective dates. | Reuse a named context. Show missing choices without inventing a benchmark or hurdle. | Test two accounts, a changed policy, absent benchmark, insufficient FX and a case with no portfolio. |
| W14.2 | Compare uses of capital | Calculate a hypothetical user-entered size including cash or replacement funding, dates, distributions and explicit costs. | Compare cash, a holding or another case with the unchanged book. Separate future return assumptions from present valuation gaps. | Test zero size, fees, dividends, incompatible horizons, price conflicts and split history. Reproduce the before and after arithmetic. |
| W14.3 | Stress the book | Estimate exposure overlap and downside contributions where coverage supports them. Preserve unknown dependencies. | Show concentration, liquidity, common shocks and any policy conflict. Keep recorded trades in the ledger. | Model a shared customer shock and missing exposures. No stress calculation, decision or retry can create a trade. |

**Finish this section.** Document policy inputs, scenario math and reconciliation limits. Confirm that a research-only case works without a book.

## S15 Decision memo

[Release gate](product-roadmap.md#immediate-delivery-order) · [Starting files and tests](../code-map.md#investment-case-starting-points)

| ID | Work | Backend and data | Laptop interface | Acceptance test |
|---|---|---|---|---|
| W15.1 | Assemble the case | Extend the first snapshot with exact source editions, price date and currency, calculations, portfolio basis, forecasts, alternatives and unknowns. Store displayed values and references. | Populate one review page as the work progresses. Keep a short path for passes. Show gaps beside affected conclusions. | Missing input blocks its dependent calculation. Recording a real-world judgment with stated gaps remains possible. |
| W15.2 | Confirm and correct | Check revision, owner and provenance atomically. Append corrections and tolerate retried confirmation. Leave legacy unknowns empty. | Show changes from the last decision with deliberate choice and editable reasoning. Separate later amendments. | Test a dropped confirmation, stale preview, inaccessible source and two simultaneous edits. The first confirmed version must remain reproducible. |
| W15.3 | Export and reopen | Generate a version-specific private export with original labels and references. Apply authorization at read time. | Open the frozen version alongside the latest one. Mark a missing or no-longer-accessible reference. | Compare exported figures to the original after source and portfolio changes. Check that other users cannot retrieve private material. |

**Finish this section.** Reconcile the [memo template](../research/decision-memo.md) with actual saved fields. Verify legacy entries, authorization and export integrity.

## S16 Monitoring and reopening

[Release gate](product-roadmap.md#immediate-delivery-order) · [Starting files and tests](../code-map.md#investment-case-starting-points)

| ID | Work | Backend and data | Laptop interface | Acceptance test |
|---|---|---|---|---|
| W16.1 | Choose the scope | Keep held and unowned coverage distinct. Record owner, issuer identity, provider permission, revocation and eligibility before collection. | Display each watch condition, next eligible check, last success and coverage. Default any new external access to off. | Test withdrawn consent, listing changes, a sold holding, sleeping laptop and an unowned name with no permission. |
| W16.2 | Compare like periods | Bind each test to metric, basis, period, threshold and expiry. Preserve preliminary, confirmed, amended and non-reliance states and original receipts. | Explain why a test is pending, breached or unanswerable. Show the old and new observations together. | A six-month amount cannot pass a quarter-only test. Test repeated content, narrative-only change, receipt corrections and a retry. |
| W16.3 | Reopen the right work | Deduplicate actionable changes by case and dependency. Keep calculation previews separate from approved inputs and private notes. | Surface a reason and one next action on Today. Offer retain, revise or retire with rationale. | Simulate offline, quiet, expired and incomplete checks. Keep the original decision intact after a revision. |

**Finish this section.** Document separate watch permissions, revocation and missed-check recovery. Use offline fixture replays before any separately authorized live test.

## S17 Outcome review and learning

[Release gate](product-roadmap.md#immediate-delivery-order) · [Starting files and tests](../code-map.md#investment-case-starting-points)

| ID | Work | Backend and data | Laptop interface | Acceptance test |
|---|---|---|---|---|
| W17.1 | Score forecasts | Keep the original prediction and first eligible actual alongside later corrections. Track horizon, sample size, error and interval coverage against a simple baseline. | Show comparable actuals, revised figures and unscored reasons. | Test future leakage, new definitions, missing actuals, repeated reports and overlapping event families. |
| W17.2 | Explain the outcome | Add dated follow-up checkpoints without replacing the existing journal review. Separate cash flows, benchmark, repricing and unexplained differences. | Compare reasoning and result. Ask for one lesson. Label hypothetical outcomes for passes and watched ideas. | Review a strong thesis with a poor price outcome and a weak thesis with a favorable one. Retain missing benchmark and cost caveats. |
| W17.3 | Evaluate assistance | Compare corrections and later usefulness against simple rules. Preserve user isolation, opt-in, model metadata, abstention and reversible ranking. | Show coverage, uncertainty and unjudged events. Keep protected work visible and personal feedback voluntary. | Use the [ranking protocol](#later-day-ranking-protocol). Check independent held-out data and protected misses. No market-performance claim follows from relevance. |

**Finish this section.** Document measurement and holdout rules. Keep real research days separate from fixtures and assisted trials. Record unmet evidence requirements explicitly.

## Earlier laptop work

W1.1–W9.5 retain their December 14 identifiers. The [installed scope](product-roadmap.md#installed-laptop-scope) and [dated checks](../current-state.md#laptop-follow-up) distinguish the original requirements from measured behavior. Retest affected paths. Keep keyboard access, zoom and laptop resizing in scope.

## S1 Performance

[Domain owners](../code-map.md#filings-and-financial-evidence) · [Release gate](product-roadmap.md#installed-laptop-scope)

[Reproduction commands](../execution-runbook.md#reproduce-the-financials-and-valuation-benchmark) · [Read contracts](../reference/workflows.md#financial-evidence-reads) · [Candidate limits](../limitations.md#what-is-not-product-ready)

**W1.1–W1.5 passed on the isolated December 14 build.** [Evidence](../current-state.md#december-14-s1-isolated-validation) covers the original and revised answers, both browser widths, failures and speed. See the [later installation](../current-state.md#december-15-laptop-activation) for the signed-in check.

The S1 candidate selects at most 2,001 eligible revisions before reading five JSON fields per distinct source document. PostgreSQL materializes the two stages. SQLite retains the same selection rules. The original company checks, order and overflow signal remain in the query. The page shares the issuer read with its layout for one render. It loads reviewed history and normalized snapshots on request, reducing ten initial financial reads to eight. No shared model cache, new index, data migration or background job is required.

| ID | Task | Backend and data | Frontend | Acceptance test |
|---|---|---|---|---|
| W1.1 | Establish the same benchmark | Time database work, serialization and full response separately. Count queries and bytes per route with opaque request IDs. | Mark when the relevant financial rows and usable model controls appear. Track loading and unavailable separately. | Run 30 warm trials per route, plus five cold launches separately. Preserve baseline artifacts without financial payloads. |
| W1.2 | Remove repeated document reads | Move the bounded, ordered key selection ahead of metadata extraction. Maintain SQLite behavior. Compare old and new responses field by field. | Retain the same evidence, totals and blocked actions. Show the same reason even when a date filter is active. | Reproduce all 12 audit comparisons. Add 2,000/2,001, tied timestamps, amendment, contradictory unit, multiple currency and cutoff fixtures. |
| W1.3 | Reduce work on first open | Inventory the ten Financials calls. Deduplicate identical request-scoped reads. Return summary first and paginate evidence with a stable cursor. | Show a compact statement, deep-link to expanded rows, load comparison history on demand and restore scroll on return. | Target under 500 KB uncompressed initial Financials response. Compare total rows, keyboard access, back navigation and network requests. |
| W1.4 | Isolate failures and stale results | Bind reads to user, issuer, version and cutoff. Invalidate on review or new filing. Return explicit source and transport states. | Keep independent panels usable, disable dependent writes and ignore late responses after switching issuer. | Switch A to B mid-request, simulate timeout, switch accounts, review then reload. No cross-user data or old proposed values. |
| W1.5 | Prove speed after install | Record local timings by route and release. Compare the guarded candidate with the baseline on the same database. | Repeat the signed-in route and browser journeys on a laptop. Capture the first usable view and an expanded source. | For each slow page require warm full-response median <1 s and p95 <2 s on the four-company setup. Separately target p95 usable <2.5 s. Publish scale results and any regressions. |

## S2 Daily workflow

[Domain owners](../code-map.md#company-research-and-stock-charts) · [Release gate](product-roadmap.md#installed-laptop-scope)

See [the isolated inbox replay](../current-state.md#december-14-s2-inbox-verification) for measured counts and [the runbook](../execution-runbook.md#verify-the-today-inbox) for the validation steps. Project one grouped view from existing identities. Show both group and underlying counts. Pin material conflicts and affected saved models. Rotate remaining issuers and work types with stable ties and an aging rule. Make every source reachable in a complete list. Keep severity separate from confidence.

| ID | Task | Backend and data | Frontend | Acceptance test |
|---|---|---|---|---|
| W2.1 | Build a reconciling inbox | Return unique item IDs, grouped IDs, underlying counts, source status and a cutoff-bound cursor. Keep an ungrouped view. | Switch between Decisions and All records. Expand groups without losing list position or date filters. | On the frozen 296, flatten all pages to exactly the same 296 unique identities. Reconcile an empty queue and partial-source case. |
| W2.2 | Explain the order | Share ordering policy with the brief where applicable. Factor severity, saved-input dependency, holdings, age and diversity. Log reasons and policy version. | Offer “Why here?” and show counts for conflicts, thesis items and alerts on the first screen, even when collapsed. | On mixed workloads show each available critical category or an explicit overflow link. Retain all critical items despite hundreds of matches. |
| W2.3 | Preview a batch | Bind eligible IDs and fingerprints to company, cutoff, action and reviewer. Recheck before commit. Respect the existing 250-row limit. | Show matched fields, sample sources, exclusions and exact state change. Confirmation moves items to In progress. Promotion remains separate. | AAPL splits 71 matches and 35 exceptions on the audit copy. Test 250/251, double-click, a changed fact in the preview and a stale browser tab. |
| W2.4 | Resume after an interruption | Persist only user-scoped work position and explicit deferral with an expiry. New evidence breaks a deferral. Log the prior state. | Open a source, return to the same filter, defer with a reason or go to next. Preserve keyboard focus. | Reload, open two tabs and introduce new evidence. No skipped critical rows, invisible queue or repeated write. |
| W2.5 | Test the morning routine | Count elapsed time, distinct actions, repeat visits and hidden-item misses locally. Strip document text and portfolio values. | Add a quiet “checked through” line and a drill-down to skipped, failed and missing sources. | Using two equivalent task sets, locate a material issue and source in under 60 seconds. On the frozen set test 43 visible entries under the proposed grouping. |

## S3 Evidence

[Domain owners](../code-map.md#filings-and-financial-evidence) · [Release gate](product-roadmap.md#installed-laptop-scope)

The [isolated replay](../current-state.md#december-14-s3-evidence-replay) documents the four-company results. Separate the identity of a fact from the document where it appeared. Version the comparison rules and store an append-only receipt linking the exact source, normalized value, reviewer, scope, decision, time and superseded receipt. Reuse only a still-valid, explicit decision for the same fact and evidence. A new filing that repeats a comparative period gets a linked proposal with fresh provenance.

| ID | Task | Backend and data | Frontend | Acceptance test |
|---|---|---|---|---|
| W3.1 | Classify equality safely | Define a versioned key for issuer, tag namespace, concept, basis, consolidation, dimensions, start/end or instant, currency, unit and scale. Compare signed decimal value and precision separately. | Expose the exact differing fields and the reported and normalized amounts side by side. | Pair identical-looking totals with different currency, scale, sign, rounding, segment, 53-week year, missing instant and restated period. All ambiguous cases abstain. |
| W3.2 | Remember a specific decision | Link receipts to candidate, accession, source hash, locator and policy. Recompute on access. Migrate additively with no inferred approvals for old records. | Show who checked what, when, on which source. Provide history and a way to reopen. Keep unknown legacy status visible. | A repeat fetch of the same evidence creates zero duplicate tasks. A different reviewer, new filing, revoked receipt or manual override cannot inherit an approval. |
| W3.3 | Route the Apple exceptions | Partition 24 amendment-related and 11 conflicting rows by statement, period and root cause. Join to superseded facts and dependent versions. | Open a source comparison with separate actions for retain, propose replacement and leave unresolved. Give the reason before any action. | Reconcile all 35 exceptions on the audit copy. Test multiple amendments, missing originals, conflicting units, ties and later historical replay. |
| W3.4 | Reconcile relationships | Run only supported statement checks, with sign conventions and reported precision. Flag missing components and duplicate contributions independently of source match. | Show contributors, totals, residual and allowed rounding difference. One source can feed multiple checks with linked impact. | Use balanced, incomplete, duplicated and rounded statements. A missing component never passes as zero. A tie alone cannot promote a value. |
| W3.5 | Replay two release cycles | Run old and proposed classification side by side without writes, then test explicit write, undo by superseding and restart on an isolated copy. | Show previously checked, repeated disclosure, changed and unresolved counts separately. Let a reviewer audit suppressed items. | Replay identical imports and a later amendment with frozen expected outcomes. Target zero false suppressions and zero repeated decisions on identical reviewed evidence. Report the denominator. |

## S4 Models

[Domain owners](../code-map.md#valuation-and-assumptions) · [Release gate](product-roadmap.md#installed-laptop-scope)

See [the saved-version replay](../current-state.md#december-14-s4-valuation-replay) and [reproduction](../execution-runbook.md#verify-a-sourced-model-change). Start with the actual filing context for CashAndCashEquivalentsAtCarryingValue at 2026-09-26. Inspect the source fact and its context reference, entity, instant, unit, scope and accession. An annual label and missing start date cannot prove an instant. If unavailable, preserve the hold and identify the exact missing artifact.

| ID | Task | Backend and data | Frontend | Acceptance test |
|---|---|---|---|---|
| W4.1 | Trace the cash hold | Resolve source instance context where permitted. Require exact company, reporting scope, accession, instant, units and value. Save new evidence separately from historical facts. | One click from the hold opens the cited fact, missing field and next action. Show a verified candidate only if every check passes. | Test the genuine held case, explicit correct context, mismatched date, duration, segment and missing filing. No accidental release on absent metadata. |
| W4.2 | Construct a debt bridge | Define an inclusion policy for current maturities, long-term borrowing and leases. Prefer one supported total or non-overlapping components. Reconcile to notes. | Show included and excluded components, policy version, residual and source. Flag leases and mixed definitions. | Test overlapping totals, net vs gross, double leases, a missing note and a cross-currency issuer. Reject unsupported combinations. |
| W4.3 | Define operating working capital | Derive the period change from two comparable operating balance sets with the selected cash and financing exclusions. Retain the computation, dates and signs. | Show opening, closing and change. Display the effect on the selected cash-flow calculation and why a prior year may be required. | Test first year with no opening balance, changed classification, acquisitions and opposite cash-flow sign. Reconcile only comparable periods. |
| W4.4 | Resolve claims and remaining gaps | Separate awards requiring valuation inputs from reported compensation expense. Support documented dilution treatment and check for double counting. Route EBIT, depreciation, minority and preferred gaps by company. | Every field gets a source, a transparent derivation, an explicit assumption, supported inapplicability or an actionable hold. | Classify all 156 checks. Verify a missing awards note stays unknown, a zero requires evidence and an option adjustment cannot be silently counted twice. |
| W4.5 | Preview and save one new version | Map eligible facts to model-specific inputs. Pin the base version and rates, isolate per-driver changes and reconcile interaction residual to the total. Revalidate on save. | Show before, proposed, difference and reason. Keep unsupported fields locked. Require selection and explicit save. Offer historical replay. | A stale base fails without writes. Preview and cancel leave the original checksum unchanged. A saved version replays with the cited inputs, assumptions and currency. |

## S5 Monitoring

[Domain owners](../code-map.md#providers-and-research-lab) · [Release gate](product-roadmap.md#installed-laptop-scope)

See [historical packet results](../current-state.md#december-14-s5-earnings-monitoring) and [verification steps](../execution-runbook.md#verify-quarterly-monitoring).

Extend the existing source worker and Processing Runs. Start with submissions and allowed filing content for 10-Q and relevant 8-K items including 2.02 and linked earnings exhibits. Keep preliminary, formal, amended, GAAP and adjusted figures distinct. Reuse existing manual quarterly and transcript workflows. A clock, provider and entitlement check precede ingestion.

| ID | Task | Backend and data | Frontend | Acceptance test |
|---|---|---|---|---|
| W5.1 | Expose the coverage calendar | Store expected source type, next permitted check, last attempt, last valid result, reason and lag. Respect issuer calendars and filing amendments. | Show a coverage strip per holding. Separate “checked, unchanged” from failed, not configured, partial and no filing due. | Replay holidays, provider outage, delayed filing and a 200 response with no new accession. A failed check never yields an all-clear. |
| W5.2 | Acquire quarterly and current reports | Discover 10-Q, 10-Q/A, scoped 8-K and 8-K/A items and linked exhibits. Deduplicate by accession, part and content hash. Respect rate limits, size limits and backoff. | Render a filing timeline with source, period, release, acceptance, first seen and extraction state. Mark unsupported attachments. | Replay a genuine earnings exhibit and later 10-Q. Test malformed content, quarterly versus year-to-date, late amendments and restart without duplicate effects. |
| W5.3 | Build one event with several sources | Use issuer, fiscal period, event type and explicit references first. Keep each source assertion. Ambiguous joins go to review. Record why a document produced no event. | Show one earnings card with badges for preliminary, confirmed, changed or conflicting values. Keep distinct events separate. | Label the 46 retained documents where eligible. Report missed, extra and incorrectly merged events. Replaying the same packet produces no duplicate alerts. |
| W5.4 | Tie evidence to a testable claim | Version metric definition, window, threshold, expected direction, contradictory conditions, expiry, owner and source requirement. Link affected model inputs and holdings. | Show “supports”, “challenges” or “insufficient evidence” with for/against passages. Let the analyst retain, revise or retire the claim with a reason. | Use two consecutive-quarter rules, withdrawn guidance and changed KPI definitions. A single quarter cannot trigger a two-quarter conclusion. No silent thesis edit. |
| W5.5 | Deliver the next useful brief | Generate a draft once per eligible input set and cutoff with links to source receipts. Keep scheduled generation opt-in. Retry only recoverable failures. | Show what changed since the last read, what is unresolved and the next catalyst. Separate stale context from current evidence. | Replay the same morning twice and a partial refresh. Verify an empty brief explains coverage, a late amendment adds one update and disabled schedules stay disabled. |

## S6 Portfolio

[Domain owners](../code-map.md#portfolio-and-macro) · [Release gate](product-roadmap.md#installed-laptop-scope)

See [close replay results](../current-state.md#december-14-s6-close-replay) and [verification steps](../execution-runbook.md#verify-the-portfolio-close).

Use the existing ledger, trading calendar and performance logic. Construct a candidate snapshot for a specific session from eligible observations only. Compare to an independent statement when available, label the fictitious portfolio and block a verified label when evidence is weak.

| ID | Task | Backend and data | Frontend | Acceptance test |
|---|---|---|---|---|
| W6.1 | Prove the price date | Track market observation, exchange session, ingestion instant, staleness and source type separately. Refuse future observations at the requested cutoff. | Show verified close, date-only, delayed, missing and provisional states per line with a source link. | Replay Dec 10/11/14, an early close, a holiday and a late quote. A repeated value cannot supply a timestamp. |
| W6.2 | Reconcile a session | Replay trades, cash, income, fees, splits and eligible FX. Compare prior close plus flows and effects to candidate total with explicit rounding policy. | Display a waterfall, residual, missing evidence and intra-period cash flow detail. Provide a reconciliation export. | Test deposit, withdrawal, split, dividend, fee, missing FX and duplicate transaction. On the USD fixture require reconciliation within one cent after specified rounding. |
| W6.3 | Preserve corrected history | Use a session plus input fingerprint for idempotency. Corrections create a proposed superseding snapshot retaining both versions. Never rewrite a prior close. | Show a gap calendar, provisional preview, correction reason, source dates and original vs revised result. | Run twice, interrupt a write and introduce a corrected price. Preserve the Dec 10 snapshot checksum and compare the Dec 11 proposal with replay. |
| W6.4 | Make benchmark assumptions visible | Bind an explicitly selected benchmark and price/total-return basis to the comparison period. Align dates, currency, dividends and cash conventions. | Explain the difference between investment performance and the investor’s cash-flow experience. Display unavailable if no suitable comparison exists. | Test mismatched dates, unsupported currencies, missing benchmark and dividend treatment. Verify each displayed measure against a hand calculation. |
| W6.5 | Connect exposures to research | Join holdings as of the close to open claims and eligible saved scenarios. Separate market value, modeled effects and missing coverage. Deduplicate shared exposure. | Open a holding to see evidence changes and relevant scenarios. Show covered weight and exclude unsupported positions explicitly. | Test overlapping exposures, sold positions and an unmodeled issuer. Contributions plus residual reconcile. A scenario never changes reported performance. |

## S7 Machine learning

[Domain owners](../code-map.md#company-research-and-stock-charts) · [Release gate](product-roadmap.md#installed-laptop-scope)

See [ranking and search results](../current-state.md#december-14-s7-ranking-and-search) and [verification steps](../execution-runbook.md#verify-ranking-and-retrieval).

Distinguish relevance from factual accuracy and duplication. Store an explicit feedback history per user and canonical event with exposure and timestamps. Only eligible explicit relevance decisions train the model. Compare the current order, a simple type rule and learning on identical candidate sets. Separate genuine examples from Mock Data by provenance.

| ID | Task | Backend and data | Frontend | Acceptance test |
|---|---|---|---|---|
| W7.1 | Recover lost ratings | Read explicit decisions before deduplication and the history limit. Select the latest deliberate decision or withdrawal by user and canonical event. Keep the actionable alert separate. | Display the latest rating and its date even when a newer linked alert is unread. Explain reset and undo. | Reproduce six becoming five and six becoming zero after 500 unread rows. Both retain six after the fix. Include withdrawal, expiry, two users and ties. |
| W7.2 | Collect useful labels | Persist displayed candidates, order, eligibility, protected class and version. Treat duplicate and wrong-source flags as correction work. Never train on silence. | Rate from a brief or alert with the same result. Allow correction and show which signals train future order. | Test no rating, undo, disagreeing ratings, repeated events, local-only storage and no mixed Mock Data. Verify unchanged financial review status. |
| W7.3 | Compare three rankings offline | Freeze the candidate list at each historical cutoff. Train only on prior labels and score all methods in the background. Hold out entire event families. | Show useful items in the first five, protected misses, eligible days, uncertainty and examples that moved up or down. | Reproduce the 2,400 Mock Data trials. On genuine data use the later-day protocol below. Retain default when inconclusive. |
| W7.4 | Control drift and mistakes | Log model and feature versions, training cutoff and ordering reasons. Keep priority, holding and thesis tiers protected. Use a reversible switch per user. | Show standard order alongside proposed order, a one-click reset and why learning paused. | Test changed preferences, no labels, sparse new issuer, conflicting signals and rollback. No protected displacement or loss of original scores. |
| W7.5 | Qualify evidence search separately | Recheck the December 10 repaired fixture and as-of filters before comparing lexical search, synonyms and optional local semantic retrieval. Index only entitled material. | Display dated source excerpts, matched terms and a clear no-evidence state. Link each claim to its original page or section. | Use a new held-out question set with exact citations, paraphrases, no-answer cases and future documents. Reject future leakage, unsupported answers or worse exact lookup. |

### Later-day ranking protocol

Compare standard order, a simple event-type rule and the local model on the same candidate lists frozen at each cutoff. Fit only on earlier decisions. Keep entire event families separate. Collect independent ratings on the randomized union of the top fives plus a sample of lower-ranked items. Missing feedback is unknown. Record missing judgments and exclude incomplete comparisons.

For a later opt-in change, the proposed minimum is 30 eligible days, 100 distinct judged events and 20 labels per class. Require at least 0.25 more useful items per five against both baselines, positive lower 95% bounds using whole time blocks and zero lost protected items. Retain standard ranking if inconclusive. Revert on a protected miss or a mean loss to standard over ten fully judged days. These thresholds concern attention only.

## S8 Operations

[Domain owners](../code-map.md#platform-and-data-health) · [Release gate](product-roadmap.md#installed-laptop-scope)

See the [recovery checks](../execution-runbook.md#verify-release-recovery) and [dated drill](../current-state.md#december-14-s8-recovery). Use existing backup, restore drills and release checks. Bring forward the lightweight data and authenticated smoke checks from day one. This phase makes them repeatable and visible. Keep release switching a guarded local operator action. A failed transport stays unavailable.

| ID | Task | Backend and data | Frontend | Acceptance test |
|---|---|---|---|---|
| W8.1 | Check the whole route | Record expected release IDs for frontend, API and workers plus migration head. Run an authenticated read through the frontend to a known saved item. | Show a service matrix with last good check, latency, release mismatch and support ID. Never expose configuration values. | Stop the test API, expire the test session and point a disposable frontend at an incompatible backend. Detect each and distinguish errors. |
| W8.2 | Prevent partial switches | Preflight ports, disk, images, database identity and compatibility. Journal switch steps, keep a known-good compatible image and handle interrupted progress safely. | Show candidate, active and interrupted states with safe operator guidance. Only mark ready after signed-in smoke tests. | Interrupt before and after API replacement in isolation. Recover without duplicate workers, broadening bindings or replacing the original volume. |
| W8.3 | Verify important data | Fingerprint stable fields in the 17 groups using a repeatable snapshot, include record IDs and relationships. Maintain a migration-specific allowed-difference report. | Show counts and checks per domain and unresolved differences, with no raw private records in logs. | Detect a same-count changed value, missing link and a valid new observation. Unexpected deltas stop activation and preserve evidence. |
| W8.4 | Make source failure actionable | Record job deadlines, per-source freshness, retry budget, worker lease, last success and partial outcome. Retry only eligible steps with deduplication. | Distinguish running, slow, stalled, failed, stale and intentionally disabled. Offer scoped retry with context. | Simulate worker death, timeout, duplicate retry, disabled schedule and stale success. Verify one logical result and no double delivery. |
| W8.5 | Rehearse recovery | Run an isolated restore drill for a schema-changing release. Measure time and recovered-through point. Verify compatibility before any rollback. | Provide a concise local recovery report and a redacted diagnostic export with steps taken and unresolved checks. | Restore the test backup, open a saved model and verify fingerprints, ledger and workers. Record recovery duration and any gap. No writes to the original volume. |

## S9 Experience

[Domain owners](../code-map.md#runtime-and-dependencies) · [Release gate](product-roadmap.md#installed-laptop-scope)

The [laptop workflow](../reference/workflows.md#dated-research-on-a-laptop) and [validation procedure](../execution-runbook.md#verify-the-laptop-workspace) cover this section. Introduce each feature’s usable controls in its own section. Use this last pass for shared navigation, consistent language, progressive disclosure, accessibility and full-session testing. Reuse domain API modules and server-only authentication. Preserve old URLs, deep links and saved history.

| ID | Task | Backend and data | Frontend | Acceptance test |
|---|---|---|---|---|
| W9.1 | Preserve context across screens | Maintain a stable link contract for issuer, date, source, model version and return route. Validate ownership at every read. | Add a company switcher, active date and breadcrumb. Restore view, filters, scroll and focus after visiting a source. | Open old links, reload, navigate back and change dates. A later document cannot leak into a historical view. Never put private notes in the URL. |
| W9.2 | Use a common evidence drawer | Expose source type, publication and observation times, certainty, locator, review status and allowed actions in the existing response envelopes. | Use the same source control on a fact, chart, thesis and memo. Retain a full-page alternative and keyboard close. | Open an SEC concept, PDF highlight and expired source. Test keyboard, screen reader labels and focus return in a laptop window. |
| W9.3 | Make model changes readable | Reuse the version difference and coverage contracts. Persist personal display choices separately from model assumptions. | Provide compact and expanded tables with units pinned, changed cells labeled in text and an optional comparison drawer. | Test long labels, negative amounts, currencies, rounding, desktop zoom, resized windows and incomplete data. No clipped action or color-only distinction. |
| W9.4 | Finish with a dated research note | Assemble selected sourced claims, contrary evidence, assumptions, model version and next test into a new memo draft. Preserve history and export rights. | Preview a changes-only note, add judgment, open every citation and record what would change the view. Keep unverified claims labeled. | Regenerate after a revision. Old memo stays reproducible. Block unsupported factual statements and restricted exports. Test safe spreadsheet output. |
| W9.5 | Measure a full research week | Record local task outcomes and timings with consent. Compare equivalent input sets and separate assisted sessions. Keep a defect ledger. | Run onboarding, quiet day, earnings, corrected filing, broken source, close and return-to-work in a laptop browser. | Measure five genuine sessions plus separately labeled historical replays. Require zero lost work or silent decisions, no inaccessible critical action and a report of time and misses. |
