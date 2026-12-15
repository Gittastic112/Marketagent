# Beginner Glossary

This glossary explains the technical and financial terms used in the Market Intelligence App, especially for non-technical users.

## Core Architecture

### Frontend
The part of the app you see in your web browser (built with Next.js). It displays dashboards, buttons, and charts.

### Backend
The Python/FastAPI service that reads and writes research records, processes evidence and runs the financial calculations.

### API (Application Programming Interface)
The bridge that allows the Frontend to talk to the Backend, or the Backend to talk to external services (like the SEC).

### Endpoint
A specific URL in the API that does one specific job. For example, the `GET /api/health` endpoint checks if the server is running.

### Database (PostgreSQL)
Where application records and uploaded filing/research PDF bytes are persisted.
Runtime benchmark mirrors and the separate knowledge corpus live on disk. Neither
storage location guarantees recovery without verified backups.

### Migration (Alembic)
A versioned database change script. Generated migrations require review and
testing; Alembic does not guarantee safety or prevent data loss.

---

## Reading a company price chart

**Stored close** is the provider's end-of-day price for one listing and date. **Adjustment basis** describes how the provider treats events such as splits. **Dated source** is a document or linked event around a chart point, with its own publication date. **Thesis pin** is a private annotation attached to the observation you reviewed. [Chart walkthrough](user-guide.md#inspect-a-price-move-and-pin-a-thesis-note)

## Infrastructure

### Docker
A tool that packages software into containers. It improves reproducibility;
host architecture, configuration, networking and stored data can still differ.

### Docker Compose
A tool that groups services into a named project. The normal app, disposable tests and recovery rehearsals use different configurations. [Compose guide](../docker/README.md)

### Container
An instance of an image, such as the frontend or database service. A stopped container can still occupy disk. The app's persistent records live in its database volume.

### Environment Variable (.env)
A process setting, sometimes loaded from a local .env file. Some values are
secrets, others are ordinary configuration. Keep credential values out of commits.

### CORS (Cross-Origin Resource Sharing)
A browser rule for requests between different origins. Normal app requests use
the same-origin frontend proxy; backend CORS settings are not authentication or
a substitute for the app's signed identity and ownership checks.

---

## Data & Ingestion

### Ingestion
Bringing provider data or user-supplied files/text into audited storage. It may
be explicit or scheduled; ingestion does not mean the contents have been reviewed.

### Processing Run
A record in the database that tracks an ingestion job. It logs when the job started, how many items it found, and if it threw any errors.

### SEC User-Agent
The SEC requires anyone downloading their data to politely identify themselves. The `SEC_USER_AGENT` environment variable tells the SEC who is making the request (e.g., your email).

### CIK (Central Index Key)
A unique 10-digit number the SEC uses to identify companies. Tickers (like AAPL) can change, but CIKs are permanent.

### Mock Data
Synthetic data for isolated tests or explicitly enabled demonstrations. It is
useful even after the backend is built, but must never be confused with real sources.

### Stale Data
Stored data older than its freshness threshold. A failed fetch is separately
unavailable; it does not prove the age or validity of earlier stored data.

---

## Research decisions

| Term | Meaning in this project |
|---|---|
| Investment case | A question, supporting and contrary evidence, estimates and dated judgment for a particular security and horizon. The [proposed case workflow](product-brief.md#proposed-investment-case) would connect records currently kept separately. |
| Variant perception | How your interpretation differs from a stated market view. Name the source or label the market view as your inference. |
| Price-implied assumption | An input that could explain a dated price given other fixed assumptions. Several paths may fit. |
| Reopening condition | An event or threshold that would justify reviewing a claim. A missing observation leaves the test open. |
| Review task | A source, alert or thesis item on Today. The screen calls grouped review tasks Decisions. |
| Decision journal | A private record of your own reasoning, distinct from a transaction. [Current journal fields](reference/workflows.md#decision-journal) |
| Outcome review | What happened after a recorded decision and where the assumptions, valuation, timing or sizing may have been wrong. |

## Intelligence & Finance

### Source-backed AI
AI output linked to stored evidence and subject to review. Exact citation checks
can verify a text span exists, but do not prove the claim follows from that text.

### Scoring Model
The math used to rank if a piece of news actually matters. We use scores for Credibility, Impact, and Novelty to filter out noise.

### Narrative Tracking
Grouping isolated news events into a broader market "story" (e.g., "AI Capex Cycle"). The app tracks if a narrative is gaining or losing momentum.

### DCF (Discounted Cash Flow)
A valuation method that estimates the value of an investment based on its expected future cash flows.

### Sensitivity Table
A grid used in DCF valuation that shows how changing your assumptions (like growth rate or discount rate) changes the final estimated stock price.

### Portfolio
A named group of holdings, cash, and transactions (e.g., "Personal Portfolio").

### Holding
A position currently owned in a portfolio (e.g., 10 shares of AAPL).

### Transaction
A historical portfolio action (buy, sell, dividend, fee).

### Cost Basis
What you paid for a holding, including price and fees.

### Market Value
What the holding is worth using the latest available price.

### Unrealized P&L
Profit or loss on a holding that has not been sold yet.

### Portfolio Weight
How much of the portfolio a single holding represents (e.g., 18%).

### Exposure
What the portfolio is sensitive to (e.g., sector exposure, country exposure, interest rate exposure).
