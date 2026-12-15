# Valuation and assumption methods

For an issuer valuation, start with a dated financial revision, review the draft's remaining inputs, preview the calculation and confirm the version with a reason. The research date controls financial revision and benchmark eligibility. Other inputs retain their own dates. [User walkthrough](../user-guide.md#review-a-filing-and-valuation) · [First-valuation implementation](../../backend/app/services/first_valuation.py)

## Calculation owners

| Question | Where to look |
|---|---|
| How are cash flow, WACC, terminal value, the equity bridge, projections and sensitivity calculated? | [DCF engine](../../backend/app/services/dcf.py) · [Valuation owners and tests](../code-map.md#valuation-and-assumptions) |
| Which other models are available? | [Reverse DCF](../../backend/app/services/reverse_dcf_service.py) solves against a supported saved basis subject to convergence. [FCFE and dividend discounts](../../backend/app/services/fcfe_ddm_engine.py) use explicit, single-stage inputs. The [feature register](../roadmaps/feature-register.md) covers sector-specific models, synthetic ratings, macro sensitivity and experimental options. |
| How are relative prices compared? | [Relative valuation](../../backend/app/services/relative_valuation.py) uses reviewed benchmark or peer inputs. A saved DCF comparison retains net income, book equity, revenue, margin, currency and scale. Missing EBITDA stays unavailable. Applying a reviewed peer input requires the exact preview and its source basis. For a dated saved model, the comparison checks every included peer and target source against its valuation date, returns the reviewed set version and withholds unverified workbook editions. An archived workbook can qualify if its exact publication is documented. [Peer review limits](../limitations.md#relative-valuation-and-peer-review) |
| What happens on save or retry? | The [first-model review](../../frontend/components/valuation/first-model-review.tsx) previews before confirmation. Subsequent edits use [saved assumption versions](../../backend/app/services/assumption_versions.py). Each version retains its calculation basis, source selections and decision history. A model classification check runs before attaching a proposed version to the open model. A held proposal stays out of its version history even before a refresh. |

Draft and saved-model forms accept decimal rates where specified. Historical invalid units remain visible and block calculation and sensitivity until corrected. Missing comparison prices require acknowledgement in the draft, and a supplied price must be positive. Quality diagnostics and any estimate remain attached to their basis. The option panel checks saved FCFF currency, equity and shares. Legacy custom-base option calculations retain their compatibility status. [Valuation boundaries](../limitations.md#valuation-boundary)

### Compare a saved balance with its filing

The [balance comparison](../../backend/app/services/input_bridges.py) tests cash and equivalents alone, then adds current securities, then adds noncurrent securities as well. Each row stands alone. The debt row includes commercial paper, current and noncurrent term debt and finance leases only when the separate term-debt note reconciles. The note is checked once and never added. The difference is closing balance less saved input. Movement is closing less opening, with matching issuer and currency and 350 to 380 days between observations from the same filing. Missing, conflicting and overlapping evidence withholds the affected figure. All comparisons are read-only.

## November 12 four-company valuation exercise

Each example uses a filed annual revenue revision and an explicit financing, cash and share-count basis. The strict preview withheld a per-share value for all four companies. In the conditional case, starting sales growth follows the last annual change with a 0% floor and a 10% cap, then fades to 2% by year ten. Operating margin stays at the reported base. The example uses a 25% tax rate, sales-to-capital of 2, a 10% discount rate and 10% terminal return on capital. These are illustrative assumptions for an independent calculation check.

| Issuer | Filed sales revision | Conditional enterprise value, USD billions | Conditional equity value per diluted share, USD |
|---|---:|---:|---:|
| AAPL | 1123 | 1,751.1 | 115.89 |
| NVDA | 1185 | 1,490.7 | 60.33 |
| META | 1246 | 935.8 | 329.84 |
| GOOGL | 1304 | 1,426.5 | 108.49 |

The installed owner had zero saved peer sets for the four companies. The database also had zero US pricing workbook editions with verified publication by November 12, so this exercise supplies no peer-relative price. The second version increases target operating margin by one percentage point and preserves the original version. Both versions preserve the conditions on financing. The receipt identifies the original filings and the dates and basis of all eight conditional inputs for each issuer. Rerun the public example with the packaged verification script. [Inputs, independent calculations and results](../../data/reviews/issuer-valuation-scenarios-20261206.json) · [Replay command](../../backend/scripts/README.md)

## Assumption methods

The engine stores the chosen method, applied value, source, confidence, review state and notes. It supports risk-free rates, equity risk premiums, beta, cost of debt, tax, margin, sales-to-capital, terminal growth and return on capital. Reviewed company facts take precedence over applicable benchmark estimates. A custom assumption remains available. [Method service](../../backend/app/services/assumption_methodology.py) · [Provenance model](../../backend/app/models/assumption_methodology.py)

| Endpoint under `/api/assumptions` | Purpose |
|---|---|
| `GET /methods/{assumption_key}` | Inspect available methods for a country, with optional industry and currency. |
| `GET /country/{country}` | Get the country's available assumptions with the same optional filters. |
| `POST /valuations/{valuation_id}/select-method` | Record a reviewed selection or a custom override for an owned valuation. |

The mounted controls are [draft review](../../frontend/components/valuation/autofill-draft-review.tsx) and the [saved workspace](../../frontend/components/advanced-workspace.tsx). The standalone method selector was retired. Draft creation can acknowledge eligible current defaults together. [Assumptions API](../../backend/app/api/routers/assumptions.py)

### Source and publication basis

An unseeded service offers the custom method and has no source-backed default. Versioned January 2026 India and US workbooks supply benchmark priors. A sourced value retains its dataset ID, hash, date, path, sheet, row and column. The India WACC workbook's D10/D11 cells contain global weighted averages. Preserve that label.

The versioned importer handles `betaIndia.xls`, `waccIndia.xls`, `taxrateIndia.xls` and `countrytaxrates.xls`. The US intake loads six dated contracts covering beta/WACC, margins, reinvestment, ROE and working capital. Missing cells stay missing. A stored FRED DGS10 observation can supply a dated USD risk-free proxy. Eligibility for the research date requires publication evidence for the dataset version. [Data sources](../data-sources.md) · [US benchmark intake](../operations.md#us-benchmark-intake) · [Outstanding disclosures](../limitations.md#selected-company-review-follow-up)

### Industry mixes and review

Aggregation version 2 applies revenue weights to margins, net capital expenditure/sales and working capital/sales. Blended sales-to-capital is `1 / sum(revenue_weight / component_sales_to_capital)`. Every component must be present and finite, and capital ratios must be positive. The calculation normalizes accepted rounding differences to the actual total. A missing component withholds the field.

Revenue weights alone cannot establish capital weights, equity weights or matching growth periods. Multi-industry ROE, ROC, beta, WACC, financing ratios and multi-year growth require an appropriate basis. Absolute financing totals are excluded. Segments mapped to one industry retain that industry's own prior. The aggregation version participates in the draft source signature. A refresh preserves explicit manual edits.

The DCF tax default uses reviewed company effective tax when available, then the country marginal rate. Industry effective tax is an inspectable alternative. Bridge, share-count, payout, price and special-case fields need their own evidence or reviewed assumption. The [decision register](../roadmaps/review-decisions.md) records historical mix choices, including the October 22 provisional mixes and withheld Reliance allocation. The [financial ledger](../limitations.md#selected-company-review-follow-up) records the current four-company scope.

Valuation doctrine and source materials live in the [knowledge base](../../damodaran_knowledge_base_v1/INDEX.md). Prior specifications and six source-batch plans remain in the [valuation plan archive](../archive/plans/valuation-agent/).

### Dated selections and lease treatment

In a first-model preview, **Suggest dated revisions** proposes the available revenue, net income, cash and operating lease revisions for the research date. Apply the selection to verify the exact period and source. Cash requires the cash and equivalents total. An operating lease requires the total liability. A restricted-cash aggregate, a current or long-term component alone, an unknown balance date, or an analyst override cannot qualify.

For FCFF, an explicit payment schedule can replace the draft lease deduction. The estimate discounts each full-currency payment at the supplied borrowing rate for its year, beginning at the end of year one. For example, 110 in year one and 121 in year two at 10% give a present value of 200. The comparison holds enterprise value fixed. The analyst must first adjust operating inputs and exclude these leases from debt. The app cannot infer those adjustments. A schedule cannot be combined with a dated or scenario lease input. Confirmation preserves the schedule, rationale and comparison with the model version.

## Case forecast paths

Start with a saved, current FCFF or compatible distressed model. A case forecast makes detached central, stress and favorable calculations. Each annual growth rate receives the specified decimal shift. The operating margin path captures cost changes. Reinvestment uses the change in revenue divided by sales to capital. Working capital is already inside that method. The existing engine discounts cash flows at WACC, applies the terminal spread and reconciles the equity bridge including leases once. The preview holds for missing debt or other bridge inputs. Stress the funding rate, growth, margin, dilution, tax or reinvestment directly. A conditional cash input stays in the case revision.

An optional reverse calculation uses a verified unadjusted listing close within seven calendar days in the same currency. An ambiguous session, split across the basis, unsupported calendar or stale price withholds the comparison. Each implied growth, operating margin or initial WACC solution holds the other saved inputs fixed. A missing solution remains unavailable. Published peer pricing keeps its dated comparison, exclusions and minimum coverage rules. Consensus and guidance are unavailable in this view. The per-share range is conditional on the entered paths. It is neither a probability interval nor a trading instruction.
