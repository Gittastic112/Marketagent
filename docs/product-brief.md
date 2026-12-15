# Product brief

## Problem and intended user

An equity researcher needs to turn an observation into a defensible personal judgment and later understand what changed. The researcher may pass, wait, investigate or decide how the idea fits a portfolio. A useful tool preserves the reasoning at the time, including the strongest objection.

The app supports personal research in US and Indian equities with USD portfolio reporting. The local research/demo release uses four US issuers, Apple, NVIDIA, Meta and Alphabet, plus hypothetical holdings and labeled Sample research. Indian filing intake and provider examples have their own evidence. Professional data licensing and public hosting require separate scope. [Current scope](limitations.md#confirmed-scope-and-input-checklist) · [Capability register](roadmaps/feature-register.md)

## Core workflow

Use the [research questions](research/README.md) and [screen guide](user-guide.md#from-an-idea-to-a-decision) today. Company lists, sources, financials, thesis notes, valuations, portfolio analysis and the decision journal exist. On the earlier installation the researcher connects those records manually. The [case build](case-validation.md) links them in one private workflow. See the [observed workflow](current-state.md#signed-in-workflow-review) and [limitations](limitations.md#investment-case-gaps).

For a new idea, start with the observation and the fastest way to challenge it. For a holding, begin with the last judgment and compare changes. For a decision due for review, compare the original hypothesis with what became observable afterward.

## Proposed investment case

One [candidate case](user-guide.md#investment-cases-in-the-new-laptop-build) groups an original question, the securities and horizon involved, dated claims, opposing evidence, model versions, alternatives, a decision and its next test. Several questions can concern the same issuer. Unowned ideas should be possible without creating portfolio activity. An issuer’s financial statement can support more than one listing, while a quote or a per-share result must retain the exact security.

The proposed laptop interface would have five destinations. These names describe a design. See the [actual route inventory](route-inventory.md) for the current screens.

| Destination | First question | What should be visible first |
|---|---|---|
| Today | What changed that could affect my view? | Case, change, consequence, freshness and one next action. Keep routine receipt counts secondary. |
| Ideas | Which question deserves more time? | Origin, reason to pass or investigate, watch condition and age. |
| Cases | What do I believe and why? | Main claim, strongest objection, dated estimate range, blocking evidence, next test and a [decision preview](research/decision-memo.md). |
| Portfolio | What would change in this book? | Comparison with no change and a named alternative, common exposures, liquidity, costs and gaps. |
| Reviews | What did I learn? | Original prediction alongside comparable actuals, outcome, missed assumptions and a lesson. |

Keep case progress, data quality and portfolio ownership independent. A case can be waiting for evidence while a holding remains in the book. Missing cash may block a strict valuation while leaving the business analysis usable. A price change alone cannot rewrite the original thesis.

## Automation boundaries

| Let software do | Present for judgment | Keep under explicit human control |
|---|---|---|
| Check permitted sources, preserve receipts, compare periods, find repeated work and calculate supported scenarios | Possible evidence links, competing explanations, material input changes and their effect on a case | Ambiguous accounting, promotion of evidence, assumption changes, case conclusions, risk tolerance and external access |

Use [financial evidence policy](roadmaps/financial-automation.md) for source decisions and [ranking criteria](roadmaps/delivery.md#later-day-ranking-protocol) for learning. A ranking test can measure research usefulness. Forecast quality and personal investment outcomes require separate evidence.

## Product principles

- Lead with the conclusion and material gaps, then offer metrics, sources, and detail.
- Keep facts, source summaries, calculations, assumptions, AI interpretations,
  estimates, and Mock Data visibly separate.
- Retain source links, as-of dates, freshness, uncertainty, and review state.
- Preserve missing, zero, stale, failed, partial, and unconfigured states.
- Treat AI as optional interpretation support. Exact quotes and generated
  confidence do not replace source review.
- Keep calculations deterministic in the backend. Review and versioning precede
  changes to trusted evidence or saved assumptions.

## Non-goals

Automated trading, buy/sell recommendations, broker credential storage,
unapproved scraping, and implied trading-grade real-time data are excluded.
Public deployment requires a separate security and operating design.
The interface must not invent values or claim unavailable provider coverage.

The [roadmap](roadmaps/product-roadmap.md#immediate-delivery-order) owns priorities and the
[limitation ledger](limitations.md) owns unresolved gaps.
