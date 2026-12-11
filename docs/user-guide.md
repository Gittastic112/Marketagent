# Research workflow guide

Sign in to the local app. A fresh installation can be empty. Add the company and sources you want to study, or open a company that already has records. [First-time setup](local-development.md#start-and-sign-in)

## Start on Today

Choose a portfolio and select **Show portfolio**. The four summary cards show its dated snapshot value, alerts to review, tracked companies and thesis notes. The Daily Intelligence Brief and active alerts come next. **Continue your research** shows up to six items for the selected filter. Open a company for its full history.

A sample portfolio represents hypothetical holdings, even when its prices come from original market records. Open **Portfolio basis & assumptions** for context. Expand **Source activity** for recent processing failures or open **Data Health** for the detailed record.

Use the top-bar search button or **Cmd/Ctrl+K** to find a company or stored evidence. On the full search page, choose **Search exact source passages**. Set the issuer, publication cutoff or recorded time to narrow the evidence. Open a match to see the quoted text, original record, page or text offsets and source fingerprint. **Return to passage results** restores your filters.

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

1. Open the company’s **Financials** tab and select **Financial review plan**. Choose the relevant model track. An optional latest year selects a three-year checklist.
2. Open the linked filing, page or candidate. Check period, currency, scale and accounting scope. Keep unresolved components open. Promotion is an explicit review action. [Selected-company financial gaps](limitations.md#selected-company-review-follow-up)
3. Open a valuation draft, set **Research date** and expand its source selection. Inspect a revision, choose the intended field and select **Apply source selection**. Review any hold, including a partial debt balance. The draft keeps your selection when you reopen it. The date applies to the selected financial revisions and benchmark eligibility. Review the origin and date of each remaining draft input separately.
4. Enter a reason and select **Preview first valuation**. Inspect the calculation and its warnings. **Confirm and Create Model** saves that version and its source references. If the response is interrupted, retry the same confirmation. For a conditional scenario, enter each missing amount, period, units, evidence date, source and reason in the first-model review. Inspect the historical and conditional columns before confirming. Reopen the saved version to inspect or download the same assumptions. Open version history for the original basis. Later changes use the saved model’s own preview.

**December 6 installation.** In Financials, **New evidence for recorded inputs** links both to the new candidate and to the recorded source. Expand **Supporting disclosures** to see the components available for a reconciliation. A keyword link searches only that company’s documents. A passage match opens evidence for review.

In a valuation source-refresh result, expand **Potential outlook passages** to see the annual filing date, management’s exact words and a link to the original. An explicit annual capital-spending or effective-tax-rate range also shows its target year and units. Read the conditions in the quotation and check for a later interim update before using the range in a forecast.

To examine a missing total, set the historical date above **Compare a financial assumption with historical evidence**. Enter the target period end, a conditional amount in full currency units or shares, its source and reasoning, and the date that evidence was available. Select **Compare input**. A later evidence date needs an appropriate scenario knowledge date. The two columns show the historical value or its hold reason alongside the conditional result. This is a read-only input comparison. Model saving and valuation sensitivity have their own workflow.

## Record a decision on a stock chart

On the thesis that holds your pin, choose **Review this observation**. Select the assumption, the original you inspected and an optional valuation version. Choose to retain the assumption, propose a change or request more evidence. Enter your reason, preview and save it to thesis history. A date-only filing leaves its order relative to the close unknown. To revise a valuation, open the linked version and review the model change separately.

## Use the brief and private research

Open **Daily Brief** to inspect source-linked events and the coverage window. **Refresh stored evidence** creates a deterministic brief. Expand **Add or browse private research sources** for private text or PDF intake. **Local Brief Schedule** controls optional scheduling.

An optional external AI scan requires its disclosed scope and your permission. Inspect exact citations, check numeric or period flags and record your rationale before approving an output. Editing citation evidence resets approval and retains the earlier receipt.

## Use Research Lab

**Companies → Research lists** keeps named, ordered sets for the signed-in researcher. Open a member to return to its company. On a saved valuation, **Compare saved model, peers and sources** opens the selected version beside its peer comparison and sources. Drag the width sliders on desktop. The panels stack on a narrow screen. **Browse company filings** opens separately cataloged originals and can display a specific physical page of a retained PDF.

Edits to saved valuation inputs are retained in the current tab for the same user, model and version. Returning to that version restores the draft. **Discard unsaved changes** reloads the saved values. Use **Preview changes** and confirm the new version to persist an edit to the model.

Open a portfolio and choose **Research portfolio history**. Select two dates and, for a historical review, the UTC time by which the evidence had to be recorded. Inspect each interval’s opening holdings, NAV, activity and original closing prices. A blank benchmark means the account has no eligible comparison for that interval. The **Account performance report** uses recorded NAV and external flows. **Hypothetical allocation** and **Hypothetical simulation** use the selected opening rule. Using later-recorded opening weights requires an explicit choice. A saved run retains the exact inputs and exclusions for export or replay.

**Issuer actions and market interruptions** takes a ticker, listing MIC, event window and public-information cutoff. The result separates the record, distribution, payment and trading dates. An interruption shows the affected symbols and the time trading resumed. Open the source beside the event to check what was known by the chosen date.

For supported issuers, choose **Earnings transcript** under **Source and document adapters**. **Issuer transcript editions** can replay retained originals, compare calls, or check an overlapping period for corrections. Each passage keeps its edition and source. A saved classification records your interpretation. Any change to a valuation still goes through the valuation workflow. Use **Enable transcript polling** to register that company with the local worker.

For economic data, choose **FRED vintage observations** and select initial release or latest eligible revision. Expand **Selected observations** to see the reported values, units and revision dates. A partial page count, an explicitly missing number and a date preceding first publication have distinct results.

Open **Historical security identity** to look up a ticker on a trading date and choose when the evidence had to be public. **Queued OpenFIGI lookups** submits a current mapping and shows its worker, processing run and saved result. Open **Named research presets** beside a saved calculation to keep a version of its inputs. Replaying a version compares the new output and dependency versions with that original run. [Adapter guide](adapters/README.md#market-identity-and-calendar)

Open **Advanced → Research Lab**. Choose an operation and inspect its configuration and input basis. Allocation, simulation and return reports use the return series supplied to that run. Reference peer discovery proposes candidates for review. Saved research runs can be reopened and exported. A provider entitlement or optional dependency may be required for some operations. [Adapter and Research Lab guide](adapters/README.md#start-in-the-application)

## Review portfolio and macro results

In **Portfolio**, check holdings, cash flows, quote dates, FX and benchmark coverage for the chosen period. Under Setup, the price/FX importer previews the exact CSV before applying it. Review the source URL, market date, price type and any duplicates. To save a retrospective value, import the verified closes, select their trading date and capture the snapshot. Open Performance for the same end date to compare the saved capture with a fresh replay. Missing values can make a result partial or unavailable.

If a holding’s saved Base DCF uses conditional financial inputs, the portfolio withholds the ordinary gap between the DCF and the market price. Open the saved valuation to see its conditional result and the dates behind it. The holding’s market value and portfolio NAV use the recorded market price and FX.

When the eligible price predates a recorded split or bonus, the app withholds the position value until a compatible price is available. A benchmark comparison uses a single identified series for its boundary and cash-flow dates.

In **Macro Workbench**, supply chronological periods and consistent currency, scale and factor directions. Enter zero only when the input is actually zero. Calculations use the explicit inputs. Covered segment or scenario contributions can be partial. [Feature register](roadmaps/feature-register.md) · [Known limitations](limitations.md)
