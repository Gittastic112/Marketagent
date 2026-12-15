# Product roadmap

## Immediate delivery order

**December 15, 2026.** The [installed build](../current-state.md#december-15-laptop-activation) covers S1–S9 in laptop browsers. Phone-specific work is deferred. See the isolated [S8 recovery](../current-state.md#december-14-s8-recovery) and [S9 research journey](../current-state.md#december-14-s9-laptop-research). The five genuine research days remain a [post-build study](#after-the-full-product-is-built). The [handoff](../HANDOFF.md#next-work) identifies the current task and [dated validation](../current-state.md#dated-validation) distinguishes candidate checks from installation. Only the [milestone board](completion-tracker.md#milestone-board) scores the accepted local demo. Its M01–M10 identifiers are independent of S1–S9 below.

| Section and five work items | Engineering days | Evidence required to advance |
|---|---:|---|
| [S1 · Speed up the two slow pages](delivery.md#s1-performance) | 7–12 | Equality comes first. Black-box tests must preserve every answer and hold, including the Apple cash block. Save before/after percentiles, query plans, request sizes and browser traces. A 60× isolated query result alone does not pass. |
| [S2 · Make Today a decision queue](delivery.md#s2-daily-workflow) | 8–13 | The user can identify high-priority exceptions, inspect the source and return without searching. Count real decisions and time separately from screen compression. Do not mark 257 items reviewed as a consequence of grouping. |
| [S3 · Review only what changed](delivery.md#s3-evidence) | 13–22 | Read-only replay of the four-company snapshot must preserve every exception and historical version. On labeled untouched cases, any material false suppression blocks auto-collapse. Until enough varied filings exist, keep comparison suggestions visible for review. |
| [S4 · Explain every valuation change](delivery.md#s4-models) | 17–29 | A reviewer can reproduce one eligible changed input end to end and see the precise reason for every remaining hold. Demonstrate at least one genuine-input success and one genuine hold. The correct Apple outcome may still be blocked. |
| [S5 · Follow earnings from filing to thesis](delivery.md#s5-monitoring) | 16–28 | Demonstrate release → filing → amendment on a permitted historical packet and a quiet interval. For the covered issuer-period, manually label all expected material developments and compare every output. Block unattended expansion on a missed critical event, an inaccessible source or a false all-clear. |
| [S6 · Reconcile the portfolio close](delivery.md#s6-portfolio) | 12–22 | On the example book, replay a complete and an incomplete session, reproduce the reconciliation independently, show a correction without mutating history and keep unsupported return comparisons unavailable. Actual account accuracy remains a separate qualification. |
| [S7 · Make learning earn its place](delivery.md#s7-machine-learning) | 12–21 | The stage passes when feedback, replay and fallback work even with zero labels. Enabling learned order is a separate gate. Publish comparisons against the better simple baseline and inspect every serious miss. Never claim investment performance from a relevance test. |
| [S8 · Make every update recoverable](delivery.md#s8-operations) | 11–20 | Simulate an interrupted upgrade, failed fetch and unavailable provider in isolation. Demonstrate deterministic recovery, a working signed-in journey and matching records. Keep switching and any destructive recovery under explicit operator control. |
| [S9 · Turn the screens into one workspace](delivery.md#s9-experience) | 12–22 | A user starting at Today can find a material change, verify a source, keep or revise an assumption, explain the portfolio implication and save a dated note. Repeat after a restart and with one source offline. Record what still required help. |

## Planning rule

Finish one section end to end. Use the [implementation map](../code-map.md#delivery-starting-points) and the [task breakdown](delivery.md) for the requested section. Record the revision, data basis, changed behavior, tests, browser result, active limitations and recovery path. Separate source changes, isolated qualification, authorized installation and personal use. A successful build cannot substitute for an installed check. Keep a blocked section visible with the precise missing input and effect.

One engineer working serially on the current four-company USD example would need an estimated 15–25 engineering days through S2, 61–104 through S5 and 108–189 through S9. Reassess after S1 and S3. These estimates include tests and exclude time waiting for new filings, permission, provider access or personal labels. [Verification environments](../execution-runbook.md#choose-the-right-environment) · [Scope and evidence](../limitations.md#confirmed-scope-and-input-checklist)

### First section in practice

- Days 1–2. Freeze signed-in timings and expected results including the existing cash hold, revision limit and historical cutoff.
- Days 3–5. Compare the bounded query with the control. Check equality before performance on large and shared documents.
- Days 6–8. Reduce initial bytes. Test independent failures, late responses, cross-user separation and keyboard navigation.
- Days 9–10. Recheck warm and cold HTTP and browser results. Keep any uninstalled build labeled as a candidate. Allow extra days if the gate fails.

The ten-day example sits inside the S1 estimate. [Measured baseline](../current-state.md#dated-validation) · [S1 work items](delivery.md#s1-performance)

### Review repair sequence

The November review belongs to the accepted release. Retest affected behavior when changing it. [Repair ledger](../limitations.md#returned-code-review) · [Intake register](../../data/reviews/code-review-intake-20261115.json)

## Source and expansion prerequisites

The December 7 expansion, first December 13 research release and subsequent research improvements are distinct earlier deliveries. [Accepted demo and expansion gates](../archive/plans/accepted-release-2026-12-07.md#source-and-expansion-prerequisites) · [Release history](../archive/checkpoints/2026/research-releases-through-2026-12-13.md) · [Installed evidence](../current-state.md#dated-validation) · [Financial policy and evaluation](financial-automation.md)

## After the full product is built

Use five genuine research days to assess setup, source checks, briefing, valuation and portfolio review. Record time to first material issue, repeated decisions, omissions and interruptions. Label assisted checks and historical replays separately. The study was moved out of demo acceptance. The [December 10 record](../../data/reviews/post-build-research-study-20261210.json) documents zero confirmed personal days at that date. [Scope decision](review-decisions.md#current-scope)

## Deferred

After the core works, test a management commitments ledger against comparable actuals. If repeated workbook entry dominates research time, evaluate a reversible changes sheet first. Other options include frozen consensus comparisons, point-in-time discovery screens, supplier exposure, additional reporting regimes, prediction calibration and source-bound research assistance. Each needs separate scoping and licensed inputs where applicable.

Host protection and encrypted off-device recovery require a separately scoped operating exercise. Older databases with ambiguous pricing fields or unassigned private records also require an affected backup and evidence of the fields’ meaning or ownership. Genuine brokerage history and multi-currency certification require real records and permission. Broker integration, public hosting, additional issuers, paid feeds and a Sheets alternative each need a separate decision. Trading instructions and prohibited scraping are excluded. [Scope and deferrals](completion-tracker.md#scope-revision-approved-october-17-2026) · [Source prerequisites](../limitations.md#installed-adapters-and-remaining-source-prerequisites) · [Security limits](../limitations.md#security-boundary)
