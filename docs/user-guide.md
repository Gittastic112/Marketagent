# Research workflow guide

Sign in to the local app. A fresh installation can be empty. Add the company and sources you want to study, or open a company that already has records. [First-time setup](local-development.md#start-and-sign-in)

## From an idea to a decision

### Investment cases in the new laptop build

Open **Today → New idea**, enter the question, observation, origin and date, then save. A ticker and portfolio are optional. Use **Resume case** for a possible duplicate. A listing connects a specific security. **Connect a portfolio** also works after you have started research. You can add one portfolio once. Earlier decisions keep their original context. A research list filters the choices. Neither changes ownership.

Choose **Pass** with a reason or choose **Watch**, **Investigate** or **Thesis supported** with a test and date. Add evidence for and against, a saved model, alternatives and known gaps when relevant. Inspect the preview and confirm. If the response was lost, retry the same confirmation. To correct a decision, reopen the case and record a new view. The earliest view stays in Decision history. Today shows one entry per case and prioritizes reopened claims.

For deeper work, [check the filing](#reviewing-a-case-filing), [forecast a range](#testing-a-valuation-range), [compare funding](#comparing-uses-of-capital) and [freeze a decision](#saving-and-reopening-a-decision). Then [monitor the claim](#following-a-disclosure) and [review the result](#reviewing-a-result). Each step keeps its own revision.

### Earlier company workflow

Use the [research checklist](research/README.md) to decide how much work the question deserves. The current laptop app keeps company notes, valuation versions, and the decision journal in separate places. [Copy the short entry or full memo](research/decision-memo.md).

1. **Capture.** Open [Companies](http://localhost:3000/companies) and choose the ticker. Use **Research lists** for unowned names. On the company’s **Thesis** tab record the question, original source and date. For an existing holding, begin with its last journal entry.
2. **Test the idea.** Choose **Thesis → Decision journal**. The page is called **Decision Intelligence**. Under **Variant Perception**, record Market Belief, My Belief and what would close the gap. Label any inferred market view. Under **Evidence Ledger** select the effect deliberately. The case build requires an explicit choice.
3. **Check the evidence.** Open **Today → Research workspace** and choose the issuer and date. Check the selected reporting period before interpreting a change. A newly recorded historical fact can appear first. Use **Inspect source**. A saved workspace note preserves a judgment separately from a thesis or valuation edit.
4. **Investigate only as far as necessary.** For a reasoned pass, skip to the journal. To watch, record a condition and date in your note and keep the name on a research list. Watch is not a choice in the current decision form. A list by itself does not schedule a check.
5. **For a full assessment**, [review financial inputs and the model](#review-a-filing-and-valuation). Compare price-implied assumptions, the downside case and other uses of capital. Check the [portfolio basis](#review-portfolio-and-macro-results) before interpreting a simulated change.
6. **Record the decision.** Return to **Thesis → Decision journal → Decision Log**. Choose a decision explicitly. Include date, price currency and source, exact valuation version, strongest objection, unresolved inputs and next test in the rationale. The optional price field omits currency. A journal entry does not change holdings.
7. **Revisit.** Use **Revisit saved notes** or the [earnings monitor](#use-the-brief-and-private-research) where eligible. Open **Review this decision** on the saved entry for its outcome review. The current journal allows one review per decision. Use separate dated notes for intermediate observations.

## Start on Today

The **Decisions** view groups review tasks. Its count includes financial records. For your own investment decisions, open the company’s [Decision journal](#from-an-idea-to-a-decision).

Open **Needs review → Decisions → Review source matches by company**. Select **Preview** for an issuer. Inspect the sources, exceptions and supporting components. **Cancel** leaves the list unchanged. **Confirm** moves only that selection to **In progress** for everyone using the same source records. The app keeps unresolved exceptions in the queue. Use Financials to select individual records or decide whether to promote them.

On the [installed laptop build](current-state.md#december-15-laptop-activation), **Research workspace** links a dated figure to its source, assumption, portfolio context and a private note. Use **Inspect source** and Escape to return. Compare the prior figure before deciding what changed. [Walk through a dated note](reference/workflows.md#dated-research-on-a-laptop)

**Revisit saved notes** points out a change in the cited evidence, model or portfolio and shows what you planned to check. Open the saved note to see your original reasoning. The optional **Research week** summary keeps personal days, assisted work and replays separate.

To verify the installed app, open [Data Health → Release checks](reference/workflows.md#check-the-local-release). If the app shows a fetch failure, check [the signed-in connection and services](operations.md#when-the-app-reports-a-fetch-failure) before retrying a write. A missing response cannot tell you that the review queue is empty.

Choose a portfolio and select **Show portfolio**. The four summary cards show its dated snapshot value, alerts to review, tracked companies and thesis notes. **Continue your research** shows six items per page alongside the brief and active alerts. Choose a category or move between pages. A financial item opens its exact row. Use **Return to review** to restore the portfolio, category and page.

A sample portfolio represents hypothetical holdings, even when its prices come from original market records. Open **Portfolio basis & assumptions** for context. Expand **Source activity** for recent processing failures or open **Data Health** for the detailed record.

Use the top-bar search button or **Cmd/Ctrl+K** to find a company or stored evidence. On the full search page, choose **Search exact source passages**. Set the issuer, publication cutoff or recorded time to narrow the evidence. Open a match to see the quoted text, original record, page or text offsets and source fingerprint. After a miss, **Suggest related passages** can propose similar text from eligible sources locally. It does not verify a claim. Choose **Select for comparison**, then **Compare with selected passage** on another result to check the exact quotations, editions, dates and original links together. **Return to passage results** restores your filters.

On **Evaluations**, choose **Run source review evaluation** to replay archived provider responses and controlled cases locally. Open a saved run to see where the response came from, the expected review decision and what the app actually did.

## Inspect a price move and pin a thesis note

1. Open **Companies**, select the company and find **Price history** on its overview. Check the provider, symbol, currency, adjustment basis and date of the last stored close. If multiple series exist, **Price series** switches between them.
2. Choose **1M**, **3M**, **6M** or **All**. Select a point on the chart, choose a marked date in **Key moments**, or use **Inspect date** and **Open point details** with the keyboard.
3. A diamond marks a rise or fall of at least 5% from the preceding comparable stored close. A circle marks dated source material. A square marks one of your notes. **What happened around this close?** links to stored documents and events. Material from the preceding close has its own date. Check the publication time where available. Splits and distributions can move an unadjusted close. A nearby filing alone cannot establish the cause.
4. To record your interpretation, choose **Attach to thesis**, enter **Note on this close** and select **Pin to thesis**. If the company has no thesis yet, follow the link to create one and return to the chart.
5. Open the thesis and find **Pinned price notes**. Each entry keeps the closing price, date, provider and basis you saw when saving. Its link opens the private note beside the current stored close for that date. After a correction, the note keeps the price you originally saw. The corrected chart point receives a marker only when a note is attached to that observation.

If the app finds no dated source, the reason remains unverified. A missing or conflicting close can also leave the percentage unavailable. **All** displays up to 365 stored dates for the selected series. [Price comparison and source matching](reference/workflows.md#company-price-history-and-thesis-pins)

## Review a filing and valuation

To review a particular quarter, open **Research Lab → Source and document adapters**, choose the company and **SEC filing facts**, then enter the filing accession and the exact dates. Choose **Quarter only** for the quarter’s activity or **Year to date** for the cumulative period. A balance uses a single date. On **Financials**, inspect the original, accept the candidate and select **Promote Reviewed Candidates**. Expand **Reviewed filing periods** to see the revision. **Filing public by** shows what had been disclosed by a date. **Review recorded by** shows what the app had recorded at a specific time.

For a statement continuing on the next PDF page, choose **Stored PDF extraction** and enter both physical page numbers. Open the reported cell to inspect its highlighted box, then follow **Statement heading on page** to check the currency, scale and period printed above the table.

Company Financials supplies the dated revenue, cash flow and balance-sheet evidence behind a valuation. On this installation, the local worker checks Apple, NVIDIA, Meta and Alphabet on weekday mornings while the Mac and Docker are running. You can see its results in **Data Health → Recent Processing Runs**. When a filing changes an input, open the new evidence and decide whether to revise the valuation. The existing saved version keeps its original inputs. [Scheduled collection and retry](operations.md#verify-an-unattended-financial-run)

**Review filing exceptions.** Open **Financials**. Select **Compare evidence and review history → Work through exceptions**. When you retain a record, the next exception opens automatically. Check **Previously checked** to see or reopen an earlier decision. Open questions and changed evidence remain visible. **Retry this page** reloads up to twelve rows after a connection failure. Use **Reload candidates** when the evidence changed. Check the new selection before saving. **Show exceptions** is the default. Expand **Filing changes** to compare annual changes and same-period revisions. Use the two filing links to check the originals. Choose **Show source matches** to inspect the rest or **Check retained sources** to repeat the check. The app rechecks stored annual SEC facts against their original issuer, period, filing, amount and unit. Filter by year or review group, inspect related evidence and select matching rows. Confirming records the review and moves these rows from **Needs review** to **In progress**. Promotion remains separate. A new filing version, a conflicting amount or a missing unit needs individual attention. The weekday refresh skips previously seen observations, even when their values were later corrected by hand.

1. Open the company’s **Financials** tab and select **Financial review plan**. Choose the relevant model track. An optional latest year selects a three-year checklist.
2. Open the linked filing, page or candidate. Check period, currency, scale and accounting scope. Keep unresolved components open. Promotion is an explicit review action. [Selected-company financial gaps](limitations.md#selected-company-review-follow-up)
3. Open a valuation draft, set **Research date** and expand its source selection. Inspect a revision, choose the intended field and select **Apply source selection**. Review any hold, including a partial debt balance. The draft keeps your selection when you reopen it. The date applies to the selected financial revisions and benchmark eligibility. Review the origin and date of each remaining draft input separately.
4. Enter a reason and select **Preview first valuation**. Inspect the calculation and its warnings. **Confirm and Create Model** saves that version and its source references. If the response is interrupted, retry the same confirmation. For a conditional scenario, enter each missing amount, period, units, evidence date, source and reason in the first-model review. Inspect the historical and conditional columns before confirming. Reopen the saved version to inspect or download the same assumptions. Open version history for the original basis. Later changes use the saved model’s own preview.

**Check a recorded input.** In Financials, **New evidence for recorded inputs** links both to the new candidate and to the recorded source. Expand **Supporting disclosures** to see the components available for a reconciliation. A keyword link searches only that company’s documents. A passage match opens evidence for review.

**Check the latest saved model.** Read the estimate and valuation date, then **Financial impact**. Follow the revision link to check a proposed input. A held result explains what is missing. Use the regular preview and confirmation to save a new version.

**Automatic recovery** waits for the existing worker. During a delay you can inspect the previous source attempt or cancel the queued work. Successful source steps stay recorded.

**Retry incomplete steps** uses the most recent refresh for that company and saves a separate attempt. Check the listed sources before retrying. Shared rates may affect other companies. The app rechecks draft suggestions and leaves saved models alone. A missing weekday receipt does not establish whether the worker was enabled. There is no automatic backfill.

In a valuation source-refresh result, expand **Potential outlook passages** to see the annual filing date, management’s exact words and a link to the original. An explicit annual capital-spending or effective-tax-rate range also shows its target year and units. Read the conditions in the quotation and check for a later interim update before using the range in a forecast.

To examine a missing total, set the historical date above **Compare a financial assumption with historical evidence**. Enter the target period end, a conditional amount in full currency units or shares, its source and reasoning, and the date that evidence was available. Select **Compare input**. A later evidence date needs an appropriate scenario knowledge date. The two columns show the historical value or its hold reason alongside the conditional result. This is a read-only input comparison. Model saving and valuation sensitivity have their own workflow.

In the latest saved model, choose **Inspect filing and model inputs**. Under **Compare saved cash and debt**, check each definition separately. Use **Trace amounts to filing** for the opening and closing figures. The operating checklist starts with open inputs. Clear **Show only open inputs** to see the full history. A matching balance alone never selects a replacement. [How the comparisons work](reference/valuation.md#compare-a-saved-balance-with-its-filing)

## Record a decision on a stock chart

On the thesis that holds your pin, choose **Review this observation**. Select the assumption, the original you inspected and an optional valuation version. Choose to retain the assumption, propose a change or request more evidence. Enter your reason, preview and save it to thesis history. A date-only filing leaves its order relative to the close unknown. To revise a valuation, open the linked version and review the model change separately.

## Use the brief and private research

Open **Daily Brief → Earnings monitor** and expand a holding. Under **Earnings automation**, choose draft only, recurring checks or both and click **Save automation**. Recurring SEC access requires a successful manual check first. To stop, save **Off**. Check each company’s last valid check and use **Refresh status** for the latest attempt. A paused check needs attention. Open **Filing timeline** for missing figures and links between earlier and corrected readings of the same file. Expand **Saved earnings drafts** for the dated summary. Saving a draft leaves your reading position unchanged. A complete check can still leave a metric missing. [Schedule, privacy and recovery](reference/workflows.md#quarterly-monitoring)

Under **Your research priorities**, expand **Standard order** for learning progress. The app resumes unfinished comparisons for seven days in the same view. Rate items independently and skip any you cannot judge. **Show all and edit ratings** lets you correct an answer. The thresholds describe how much evidence is still needed. They are not instructions to favor either label. [How relevance is measured](reference/workflows.md#personal-relevance-and-search)

**Your research priorities** refreshes when you open Daily Brief. A selected portfolio limits the view to its holdings. Choose **Include all my research** to include your research lists and active theses. **Rate linked alert** opens the existing review control. Useful, not useful and false positive labels inform the local ranking. Clear **Use learned order on this browser** to restore standard order.

For passage search, select a ticker, company and exchange in **Company**. Open **Exact source, page and time filters** to narrow to an individual record, source version or known-at time.

Open **Daily Brief** to inspect source-linked events and the coverage window. **Refresh stored evidence** creates a deterministic brief. Expand **Add or browse private research sources** for private text or PDF intake. **Local Brief Schedule** controls optional scheduling.

An optional external AI scan requires its disclosed scope and your permission. Inspect exact citations, check numeric or period flags and record your rationale before approving an output. Editing citation evidence resets approval and retains the earlier receipt.

## Use Research Lab

**Companies → Research lists** keeps named, ordered sets for the signed-in researcher. Open a member to return to its company. On a saved valuation, **Compare saved model, peers and sources** opens the selected version beside its peer comparison and sources. Drag the width sliders on desktop. The panels stack on a narrow screen. **Browse company filings** opens separately cataloged originals and can display a specific physical page of a retained PDF.

Edits to saved valuation inputs are retained in the current tab for the same user, model and version. Returning to that version restores the draft. **Discard unsaved changes** reloads the saved values. Use **Preview changes** and confirm the new version to persist an edit to the model.

Open a portfolio and choose **Research portfolio history**. Select two dates and, for a historical review, the UTC time by which the evidence had to be recorded. Inspect each interval’s opening holdings, NAV, activity and original closing prices. A blank benchmark means the account has no eligible comparison for that interval. The **Account performance report** uses recorded NAV and external flows. **Hypothetical allocation** and **Hypothetical simulation** use the selected opening rule. Using later-recorded opening weights requires an explicit choice. A saved run retains the exact inputs and exclusions for export or replay.

**Issuer actions and market interruptions** takes a ticker, listing MIC, event window and public-information cutoff. The result separates the record, distribution, payment and trading dates. An interruption shows the affected symbols and the time trading resumed. Open the source beside the event to check what was known by the chosen date.

For supported issuers, choose **Earnings transcript** under **Source and document adapters**. **Issuer transcript editions** can replay retained originals, compare calls, or check an overlapping period for corrections. Each passage keeps its edition and source. A saved classification records your interpretation. Any change to a valuation still goes through the valuation workflow. Use **Enable transcript polling** to register that company with the local worker.

For economic data, choose **FRED vintage observations** and select initial release or latest eligible revision. Expand **Selected observations** to see the reported values, units and revision dates. A partial page count, an explicitly missing number and a date preceding first publication have distinct results.

Under **Portfolio → Market Regime**, inspect **Tracked companies** for matching close dates, evidence IDs and volume coverage. **Calculate from a dated report** accepts one or more groups from your source. Leave missing groups blank. The preview does not change the weighted score.

Open **Historical security identity** to look up a ticker on a trading date and choose when the evidence had to be public. **Queued OpenFIGI lookups** submits a current mapping and shows its worker, processing run and saved result. Open **Named research presets** beside a saved calculation to keep a version of its inputs. Replaying a version compares the new output and dependency versions with that original run. [Adapter guide](adapters/README.md#market-identity-and-calendar)

Open **Advanced → Research Lab**. Choose an operation and inspect its configuration and input basis. Allocation, simulation and return reports use the return series supplied to that run. Reference peer discovery proposes candidates for review. Saved research runs can be reopened and exported. A provider entitlement or optional dependency may be required for some operations. [Adapter and Research Lab guide](adapters/README.md#start-in-the-application)

## Review portfolio and macro results

In **Portfolio → Close**, choose a session and select **Preview close**. A blank **Known by UTC** includes evidence available now. Enter a past cutoff to see only what was known then. A preview leaves the reported close intact.

On the **Mock Data** sample, choose December 10, 2026 at 23:00 UTC to reproduce the $42,242.83 close. Clear the cutoff to see later conflicting prices. The app keeps the original total visible and holds the new calculation. December 11 with a blank cutoff shows a provisional result because its prices have dates without source timestamps. [What was checked](current-state.md#december-14-laptop-activation)

To [compare conflicting prices](current-state.md#december-14-price-comparison), expand a holding under **Why the close is on hold**. Compare the stored prices, source times and when each record became available. The difference across the holding uses its quantity before currency conversion. Two quotes can display the same cents and still disagree. The report shows up to eight records per holding, including the first disagreement and both extremes. The JSON export uses the same limit.

When available, **Replay before conflict** selects the last whole UTC minute before the first disagreement across the holdings. The preview keeps the chosen session and benchmark basis. **Return to latest evidence** removes the cutoff. Neither action saves a proposal. Check the displayed status before relying on a replay, especially when timing or exchange rates are missing.

Go to **Data & setup → Benchmark**, enter the exact ticker and select **Find stored series**. Choose the company, exchange and provider. The first and last dates describe stored observations. Individual quotes can still be missing or unverified. Check the effective date, then save explicitly. Editing the identity fields clears the link. **Close → Benchmark evidence** shows the configured symbol and the sources for both dates. A selection made after the cutoff is retrospective. An unadjusted share action, differing closing conventions or unresolved cash flows can block a price comparison. Total return requires additional distribution evidence.

In **Portfolio**, check holdings, cash flows, quote dates, FX and benchmark coverage for the chosen period. Under Setup, the price/FX importer previews the exact CSV before applying it. Review the source URL, market date, price type and any duplicates. To save a retrospective value, import the verified closes, select their trading date and capture the snapshot. Open Performance for the same end date to compare the saved capture with a fresh replay. Missing values can make a result partial or unavailable.

If a holding’s saved Base DCF uses conditional financial inputs, the portfolio withholds the ordinary gap between the DCF and the market price. Open the saved valuation to see its conditional result and the dates behind it. The holding’s market value and portfolio NAV use the recorded market price and FX.

When the eligible price predates a recorded split or bonus, the app withholds the position value until a compatible price is available. A benchmark comparison uses a single identified series for its boundary and cash-flow dates.

In **Macro Workbench**, supply chronological periods and consistent currency, scale and factor directions. Enter zero only when the input is actually zero. Calculations use the explicit inputs. Covered segment or scenario contributions can be partial. [Feature register](roadmaps/feature-register.md) · [Known limitations](limitations.md)

### Reviewing a case filing

Open **Financial review** to see exceptions, prior reasons and affected claims. Filter to checked figures for earlier receipts. **Inspect source** keeps the row in view. **Review exact row** opens the detailed review separately. **Preview matched figures** shows every selected item before confirmation. Confirming review does not promote inputs. The separate balance comparison explains unmatched cash and debt where a saved model exists.

### Testing a valuation range

Open **Forecasts and valuation** and choose a saved version. Link the claim and a verified close when available. Describe the driver change and a failure path. Expand the stress and favorable paths, enter changes in decimal rates or the saved units, preview the cash flows, inspect warnings and confirm. Earlier forecasts and saved valuation versions remain intact.

### Comparing uses of capital

Under **Compare uses of capital**, a linked portfolio shares the latest named objectives across its cases. Set the effective date, horizon in days, cash floor, issuer limit and optional benchmark. New objectives supersede older ones going forward. The currency follows the portfolio. A historical snapshot compared with today's policy is a retrospective scenario. The benchmark is a label here. A case without a portfolio can compare an amount to cash without asserting available funds.

Use one currency and horizon for all alternatives. Enter percentage price change and distributions separately. The comparison subtracts all costs and the return forgone on the amount **plus** costs. Replacement uses the holding's total return including distributions. Everything outside the funding slice stays fixed. At 100 invested, 2 costs, 10% price change, 2% income and 3% forgone, the difference is 12 − 2 − 3.06 = 6.94. The denominator for immediate weights falls by costs. A test cannot post a trade.

A common shock multiplies each position's value after funding by its supplied exposure fraction and loss rate. Missing exposures stay unknown. The book uses the last recorded snapshot with ledger replay, matching closing marks and reconciled totals. A missing session, share change, conflicting close, stale FX or incompatible currency can block the comparison. These amounts cannot verify an executable price, market depth or tax impact.

### Saving and reopening a decision

Choose a path and write your reasoning. A pass can be short. Other choices need a next test and date. Inspect the preview for gaps, changed inputs and frozen revision numbers. Confirm to add a dated view. **Reopen a decision** puts an earlier version beside the latest one. Check the source statuses before using **Download private JSON**. Keep this file private. [Fields and exclusions](research/decision-memo.md#saved-case-and-private-export)

### Following a disclosure

Open **Monitor claims**, choose an active claim, enter the exact end of the next reporting period, set a direction and check the threshold in the reported unit. Confirm to check stored evidence. The watch is limited to this claim and listing. A held test pauses after the holding disappears. A research-only watch grants no SEC access.

Open Today or the case again after reconnecting. A pending watch can mean that the laptop has no new filing. Check the last successful external run separately. Read the prior figure, current filing state and any exclusions. Retain to acknowledge this edition, revise to test a new threshold, retire the test or revoke the watch. Record why. None of these choices change the original prediction or a provider setting.

### Reviewing a result

Open **Review outcomes** to see the first comparable formal disclosure, latest correction and distance from your original forecast. Check the units and forecast horizon. Save a checkpoint with the decision, date, what the evidence supports and one lesson. Record another as evidence changes. Earlier assessments are preserved. A review can be useful without a price outcome.

When adding an outcome, enter the cumulative figures from the original decision date. Count income and costs once. If timing, cost or benchmark data is missing, review the gaps. Watch and pass examples remain hypothetical. **Daily Brief** compares optional personal relevance feedback separately. Exclude any assisted trial there. [How measurement works](reference/workflows.md#measuring-a-case)
