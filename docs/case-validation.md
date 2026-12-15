# Investment case verification

The tests in this record use a disposable PostgreSQL restore and isolated Mock Data. They do not install the candidate, write to the normal database, enroll external checks or measure personal research time. The base checkout is `c44b8e3` with preserved local edits. Section fingerprints cover application files, case tests and migrations. The release gates live in the [roadmap](roadmaps/product-roadmap.md#immediate-delivery-order).

## S10

The migration changed only the schema marker and added an empty revision table on the December 15 copy. A separate empty database also migrated to head. The restored held case reopened with model version 14 and its exact unresolved cash source after API restart. Browser tests at 1280 and 1440 pixels exercised a three-entry unowned idea, deliberate pass or watch, interrupted confirmation, correction, reload and zoom. The two-minute check is an automated bound. Owner checks, altered passages and stale submissions run in the [case suite](../backend/tests/test_investment_cases.py). The copy contains sample holdings.


Source fingerprint `d960cad8353bb585`. 46 backend tests, 11 frontend checks, type checking and three signed-in browser journeys passed. The isolated queue reproduced 292 financial records, three thesis items and one alert. Both documentation checks use a source mirror with Git path metadata for protected and non-document targets.

## S11

Test a dated baseline, incompatible periods, currency, cross-owner upload, shared passages and a narrative-only change across two claims. Corrections supersede a specific revision. Exact matches group copied passages or identical sources. Paraphrases and indirect dependence still need judgment. [Worked example](research/README.md#a-two-sided-claim).

Source fingerprint `86aa1dce78e32400`. 55 backend tests, TypeScript and the signed-in S11 browser journey passed. The browser used dated evidence on the disposable copy, including a keyboard return to the original control.

## S12

On the December 15 disposable restore, two reads classified the same 757 candidate IDs and fingerprints. Each left 257 review matches, 35 exceptions and 465 historical rows. Elapsed time was 1.92 and 1.83 seconds for all four issuers inside the service. On a second restore, four simulated batch confirmations created 257 personal receipts and no promoted metric. Both follow-ups returned 257 checked rows, the original 35 exceptions and 465 historical rows. Zero additional confirmations were needed for those unchanged matches. The simulation measures repeated actions only. Analyst accuracy and actual time saved remain unmeasured. The saved version 14 comparison still matched debt and none of three cash definitions. The case screen offers a separate balance comparison. [Policy](roadmaps/financial-automation.md#case-review).

Source fingerprint `7e9a78c5853d3c24`. 107 backend tests, TypeScript and the signed-in S12 browser journey passed. Exception ID digest 4dbbe45eb005f93d matched both copies. The browser passed on its own after a timeout during the concurrent restore. The first overloaded run took 14 seconds for the review API.

## S13

[Forecast paths](reference/valuation.md#case-forecast-paths) reproduced three ten-year series for the restored version 14, including an identical fingerprint on confirmation. Independent two-year FCFF arithmetic checks 53.125 of first-year cash flow and the enterprise-to-equity bridge. A two-point growth reduction produced revenues of 1080 and 1112.4 in the Mock Data test. Separate saved-basis tests cover reverse solver convergence, unreachable targets and distress. The restored Apple close had only a calendar date. It could not support a verified close or reverse calculation even with the pinned exchange calendar loaded. No external price was fetched.

Source fingerprint `cd726b1f82f3a4dc`. 109 backend tests, TypeScript and the signed-in S13 browser journey passed. The first cold run exposed a pre-hydration form submission and a slow quote lookup. Private controls now wait for hydration and ordinary forecasts skip calendar loading. The rerun passed in 11.3 seconds.

## S14

The [comparison](user-guide.md#comparing-uses-of-capital) suite covers separate accounts, absent benchmark, changed objectives, a research-only zero size, costs, distributions, limits, shared shocks, changed quotes, splits and a replayed confirmation. At 100 invested from 200 cash in a 1,000 book, the test leaves 98 cash and 998 after costs. Replacing 102 of the 800 holding leaves 698. A 20% shock on 10% of the remainder and 50% of the 100 test gives a known loss of 23.96. Ledger counts remain unchanged. The restored December 10 snapshot is historical and the test returns are Mock Data.

Source fingerprint `db771a5005f6b0f3`. 88 backend tests, TypeScript and the signed-in S14 browser journey passed. The signed-in restored case correctly withheld the cash-funded test and displayed 6.94 for the hypothetical replacement. No trade was written.

## S15

The [decision memo](research/decision-memo.md#saved-case-and-private-export) test changes a passage between preview and confirmation, archives a linked private source, changes a holding and amends the decision. The first exported version retains its original position, marks the unavailable source and excludes the private title and text. A second user cannot open it. Journal tests cover the separate legacy contract. A Mock Data forecast entry preserves the original across a changed quote, model and superseding claim. Two concurrent PostgreSQL sessions on one restored case produced one new revision and one conflict. The winner retried and exported without duplication.

Source fingerprint `55f0000bc79595cb`. 84 backend tests, TypeScript and the signed-in S15 browser journey passed. The browser first timed out locating the comparison. A fresh isolated start with a role-based heading check passed in 16.3 seconds, including a parsed private download.

## S16

Offline Mock Data covers a quiet watch, a six-month disclosure, preliminary and formal observations, duplicate content, a correction, a changed passage and revocation. A held watch pauses on sale or identity drift. The existing earnings suite exercises provider permission and failed, delayed and withdrawn releases. A new case has no external collection permission. [Local checks](reference/workflows.md#local-claim-checks) require no live calls. On the PostgreSQL restore, changing one passage across two separate annual sources flagged just its own claim and produced one Today entry. Rolling back the simulated edit returned both to quiet. Expiry, non-reliance and a missed observation have separate checks. A real future filing and real-world alert timing remain unverified.

Source fingerprint `5bdf2a308862e66c`. 94 backend tests, TypeScript and the signed-in S16 browser journey passed. The browser initially waited for an overly strict select label. The accessible-role rerun passed in 13.1 seconds, including opt-in, confirmation and revocation with SEC access off.

## S17

[Measurement](reference/workflows.md#measuring-a-case) tests cover future exclusion, changing definitions, duplicated reports, overlapping periods, amended earnings, first-result retention and missing benchmarks. In a Mock Data outcome, a supported business case fell from 100 to 80, paid out 1 and incurred 2 of costs. The resulting change was −21, or 25 percentage points behind a 4% benchmark. A separate checkpoint pairs weaker reasoning with a positive change. The old journal is untouched.

The independent feedback suite uses fixtures. It exercises training separation, later ratings, whole-family exclusions, correction counts, protected displacement before ratings, trial exclusion, reversal and reset. No artificial example qualifies a real account. No personal improvement in attention, forecast calibration or returns is established.

Source fingerprint `3cc97446402b22bd`. 115 backend tests, TypeScript and the signed-in S17 browser journey passed. The browser saved a supported thesis with a negative hypothetical result, reopened the dated checkpoint and retained the original reasoning.

## Integrated candidate

The [operator guard](../scripts/release_guard.py), worker and frontend now identify the source as `laptop-20261215.3`. It expects the [case migration](../backend/alembic/versions/al12cases_investment_cases.py). The current [installation receipt](current-state.md#december-15-laptop-activation) remains separate.

| Check | Result on December 15 |
|---|---|
| Migration and recovery | Empty database and restored predecessor reached head. Only the schema marker and empty case table changed. All 17 protected groups matched. Release and recovery suites passed 18 tests. |
| Application tests | 352 focused backend tests passed with dependency deprecation warnings in the HTTP test client and market calendars. All 473 frontend tests passed. TypeScript and the default production build passed. |
| Signed-in production browser | All ten [case journeys](../frontend/e2e/investment-cases.spec.ts) passed in 35.2 seconds. The [ranking panel](../frontend/e2e/brief-focus.spec.ts) also passed with a controlled comparison. Earlier legacy journal testing verified the separate decision and outcome workflow. |
| One continuous case | The last journey started research without a book, attached it later, saved policy and three paths, compared funding, opened the frozen memo, monitored the claim and recorded a lesson. Nine revisions survived reload. A second run on the separate review copy changed only case history. The 17 protected groups and file bytes matched across that journey. |
| Fixture accounting | The journal fixture added one Mock Data company to the first copy. All original company rows matched. On the second copy, all 757 financial rows matched the first apart from the approved test review fields, timestamps and batch metadata. Exactly 257 dispositions corresponded to 257 receipt IDs. Neither copy was switched into service. |
| Forward ranking exercise | The [synthetic test](../backend/tests/test_relevance.py) used 60 earlier labels. On 30 deliberately predictable days the model found five useful items per five against two from each baseline. On ten reversed days it found zero against three. The drift rule blocked eligibility. The restored account had zero qualifying days and zero judged events. Standard order remained active. |

The first full frontend run exposed incomplete test staging and outdated dashboard expectations for the new request. Test inputs and handling of unavailable cases were corrected. The alternate Webpack check flagged two default page arguments that could be undefined. Those routes now accept the framework's props directly. A first replay on the second copy reached the API before startup completed. It passed after readiness. The financial checks verify data preservation and deterministic behavior on the copies. No automatic live provider test, personal use, paid consensus coverage or predictive advantage is implied.

Source fingerprint `650b0af6ef098715`. The alternate Webpack production build passed after the page-props correction. The combined tests are independent of installation and external enrollment.
