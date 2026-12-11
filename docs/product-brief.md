# Product brief

## Problem and intended user

An equity researcher has to connect filings, financial statements, news, thesis
notes, valuation assumptions, and portfolio exposure across separate tools.
The application puts that review loop in one local workspace.

The app supports personal research in US and Indian equities with USD portfolio reporting. The local research/demo release uses four US issuers, Apple, NVIDIA, Meta and Alphabet, plus hypothetical holdings and labeled Sample research. Indian filing intake and provider examples have their own evidence. Professional data licensing and public hosting require separate scope. [Current scope](limitations.md#confirmed-scope-and-input-checklist) · [Capability register](roadmaps/feature-register.md)

Company financials give the researcher a reusable starting point for valuation. A reported expense, debt tranche or management forecast can be accurate and still answer a different question from the model input. The financial workflow keeps the original disclosure, remembers the reviewed decision, and brings back the affected input when a filing changes. A separate scenario makes the effect of an explicit assumption visible. [Financial automation](roadmaps/financial-automation.md)

## Core workflow

1. Inspect what changed in the dashboard and Daily Brief.
2. Open the underlying source and review its identity, date, scope, and quality.
3. Inspect a stored closing-price move and nearby filings, or review a financial candidate. Pin your interpretation to the exact observed close on a private thesis. [Price history walkthrough](user-guide.md#inspect-a-price-move-and-pin-a-thesis-note)
4. Make explicit valuation assumptions, calculate, and save a version.
5. Inspect affected holdings and the basis of displayed portfolio results.

Every important screen should answer: what changed, why might it matter, how
reliable is the evidence, and what needs review next?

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

The [roadmap](roadmaps/product-roadmap.md) owns priorities and the
[limitation ledger](limitations.md) owns unresolved gaps.
