# Current state

The installed local research app covers Apple, NVIDIA, Meta and Alphabet. The portfolio is hypothetical. The [accepted demo](roadmaps/completion-tracker.md#milestone-board), [installed features](roadmaps/feature-register.md) and [next proposal](roadmaps/product-roadmap.md#immediate-delivery-order) have separate evidence requirements. A fresh installation has its own database.

## Product position

| Workflow | What is available |
|---|---|
| Today and Daily Brief | The dated portfolio summary leads to a six-item research queue alongside the brief and active alerts. Stored input counts, source links and review status are visible. Private brief intake supports text and PDF with optional, consented AI review. |
| Company research | Filing and event evidence, annual financial review, private theses and dated decisions. The chart supports a private decision on a specific thesis assumption, anchored to the original closing price. |
| Valuation | Reviewed drafts can bind dated source revisions, preview a first calculation and save its inputs and reason. Saved-model edits, scenarios, sensitivities, reverse DCF and reviewed peer comparisons remain available. The selected date on financial evidence alone does not rebase a model. |
| Portfolio | Recorded activity, dated snapshots, returns, attribution, benchmark comparison and price risk. The example holdings are hypothetical. |
| Adapters and Research Lab | Explicit market and source actions, candidate peers, hypothetical allocations, simulations and report exports with saved inputs and hashes. The analysis and Camelot profiles were installed. [Adapter guide](adapters/README.md) |
| Operations | Local sign-in, owner-scoped records, optional workers, Processing Runs, schema readiness and recovery tools. The source-refresh worker is opt-in. |

## Dated validation

### Case validation

December 15, 2026. Candidate `laptop-20261215.3` on top of `c44b8e3` uses schema `al12cases` for S10–S17. [Open a case](user-guide.md#investment-cases-in-the-new-laptop-build) to record an idea, test claims, reuse review receipts, compare forecasts and funding, reopen decisions and score results. The installed release below remains separate. [Serial checks](case-validation.md) document automated scenarios and limits.

### December 15 laptop activation

**Verified release `laptop-20261215.2`.** [PR 34](https://github.com/Gittastic112/Marketagent/pull/34) merged as `eaa729b`. The [main workflow](https://github.com/Gittastic112/Marketagent/actions/runs/49591015604) passed all seven jobs. The image source at `c8567eb` differed from the merge in two browser test files only. The recorded runtime comparison found zero differences.

All six local switch steps passed at schema `ak11workspace` and all 17 protected groups matched. The local release receipt is `output/laptop-earnings-repeats-20261215/summary.json`. To check a running installation, follow [Operations](operations.md#select-the-installed-local-stack). Earlier checks are in the [first two switches and parser replay](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-15-laptop-activation).

**Earnings.** Checks and private drafts were enabled for Apple, Alphabet, Meta and NVIDIA. The repeat comparison kept 61 receipts, grouped four repeat drafts under their originals and retained eight confirmed quarters and one preliminary quarter. The simulated next session used no provider requests. A changed filing, correction or warning still requires its own reading. See [monitor scope and retry rules](reference/workflows.md#quarterly-monitoring).

### Signed-in workflow review

On December 15 at 13:05 New York time, Data Health passed the signed-in check with matching frontend and API releases, a ready database and schema, and two current worker heartbeats. A shell probe had failed to reach the host ports. This check covered browser access, independently of the switch verification above.

| Path observed | What the installed screens showed |
|---|---|
| Today → Needs review | 296 records grouped as 43 “decisions”. The filters counted 292 Financials, three Thesis and one Alert. The source-match preview covered 257 records. These counts describe review work. |
| Today → Research workspace | For Apple on December 15, the initial selection showed a 2009 tax-expense fact alongside a November 2026 model. The selection can reflect when evidence entered the system. |
| Company → Thesis → Decision journal | The evidence form preselected Supports. The journal preselected Hold and stated that currency is omitted from the optional price. The company overview’s review link led to Thesis first. |

This was a read-only navigation check. No research decision, rating or personal study day was recorded. [How to use the existing screens](user-guide.md#from-an-idea-to-a-decision) · [Remaining workflow gaps](limitations.md#investment-case-gaps)

### Laptop follow-up

The [full S1–S9 qualification record](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#laptop-follow-up) distinguishes installed observations, isolated tests, read-only restores and Mock Data. Its per-section measurements belong to those specific builds. They do not establish personal time savings or forecast accuracy.

| Scope | Evidence |
|---|---|
| S1–S3 | Financial reads, grouped source review and reopening changed evidence. The replay classified 757 records into 257 batch candidates, 465 historical records and 35 exceptions. |
| S4–S6 | The four-company checklist retained 106 linked inputs, 48 missing and two pending. A conditional Apple cash preview left the saved model unchanged. The hypothetical portfolio replay preserved three price conflicts. |
| S7–S9 | Standard ordering remained active. Local qualification covered recovery, source navigation, dated notes and revisit warnings. The [personal study](roadmaps/product-roadmap.md#after-the-full-product-is-built) still needs genuine sessions. |

#### Detailed December 14 checks

- <a id="december-14-price-comparison"></a>[December 14 price comparison](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-price-comparison)
- <a id="december-14-laptop-activation"></a>[December 14 laptop activation](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-laptop-activation)
- <a id="december-14-2026"></a>[December 14, 2026](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-2026)
- <a id="december-14-s9-laptop-research"></a>[December 14 S9 laptop research](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-s9-laptop-research)
- <a id="december-14-s8-recovery"></a>[December 14 S8 recovery](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-s8-recovery)
- <a id="december-14-s7-ranking-and-search"></a>[December 14 S7 ranking and search](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-s7-ranking-and-search)
- <a id="december-14-s6-close-replay"></a>[December 14 S6 close replay](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-s6-close-replay)
- <a id="december-14-s5-earnings-monitoring"></a>[December 14 S5 earnings monitoring](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-s5-earnings-monitoring)
- <a id="december-14-s4-valuation-replay"></a>[December 14 S4 valuation replay](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-s4-valuation-replay)
- <a id="december-14-s3-evidence-replay"></a>[December 14 S3 evidence replay](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-s3-evidence-replay)
- <a id="december-14-s2-inbox-verification"></a>[December 14 S2 inbox verification](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-s2-inbox-verification)
- <a id="december-14-s1-isolated-validation"></a>[December 14 S1 isolated validation](archive/checkpoints/2026/laptop-qualification-2026-12-15.md#december-14-s1-isolated-validation)

## Earlier release evidence

| Date | What the record covers |
|---|---|
| December 13 | [First seven research changes](../data/reviews/seven-sections-20261213.json) and [follow-up candidate qualification](archive/checkpoints/2026/research-releases-through-2026-12-13.md) |
| December 10 | [NFCI revision review](../data/reviews/nfci-review-installed-20261210.json), [Alphabet refresh](../data/reviews/googl-valuation-refresh-retry-20261210.json) and [passage retrieval replay](../data/reviews/passage-retrieval-replay-20261210.json) |
| December 7 | [Installed expansion](../data/reviews/research-expansion-installed-20261207.json) and [domain checks](../data/reviews/research-expansion-installed-domains-20261207.json). Both Codex schedules were removed December 8. The app's source worker has its own opt-in weekday settings. |
| November 18 and 19 | [Chart coverage, installations and local source checks](archive/checkpoints/2026/chart-and-integration-checks-2026-11-19.md) · [PR 24 findings and PostgreSQL, browser and portfolio verification](archive/checkpoints/2026/integration-review-2026-11-19.md) |
| November 18 | The [combined adapter and Geist release](https://github.com/Gittastic112/Marketagent/pull/20) included the November 16 repairs. The [workflow repair receipt](../data/reviews/review-adapter-workflows-ten-sets-20261118.json) covers the next ten fixes. The [publication and recovery follow-up](https://github.com/Gittastic112/Marketagent/pull/21) records that release's final checks. |
| November 15 and 16 | [Initial review repairs](../data/reviews/review-repairs-ten-sets-20261115.json), [financial integrity and the Today layout](archive/checkpoints/2026/review-financial-integrity-release-2026-11-15.md), [evidence and model workflows](../data/reviews/review-evidence-workflows-ten-sets-20261116.json), and [research, worker and recovery repairs](../data/reviews/review-research-recovery-nine-sets-20261116.json). |
| November 12 through 14 | [Selected financial history](archive/checkpoints/2026/handoff-review-2026-11-12.md), [dispositions of the eleven held candidates](../data/reviews/financial-review-completion-20261112.json), [five-input review](../data/reviews/financial-five-input-review-20261112.json), [dated valuation input review](../data/reviews/valuation-inputs-asof-20261112.json), [workspace improvements](../data/reviews/research-workspace-ten-sets-20261114.json) and [dependency fixes](../data/reviews/dependency-security-20261114.json). |
| Earlier evidence | The [checkpoint index](archive/checkpoints/2026/README.md) covers recovery, financial reviews, installed UI checks and repository work. The [previous dated validation table](https://github.com/Gittastic112/Marketagent/blob/e3b39d404b72e69ae7084d6c77f51bd04d73f3d9/docs/current-state.md#dated-validation) preserves the longer chronology. |

## Acceptance and next priorities

The December 7 M01–M10 sign-off applies to the [agreed local demo](roadmaps/review-decisions.md#current-scope). Conditional scenarios, reviewed inputs and genuine account evidence have different requirements. Consult the [financial ledger](limitations.md#selected-company-review-follow-up), [post-build study](roadmaps/product-roadmap.md#after-the-full-product-is-built) and [next action](HANDOFF.md#next-work).
