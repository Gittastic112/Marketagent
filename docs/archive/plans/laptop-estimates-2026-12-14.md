# Original laptop estimates and order

Historical planning assumptions for the December 14 S1–S9 work. The estimates below are neither actual elapsed time nor estimates for later work. Use the [active roadmap](../../roadmaps/product-roadmap.md#immediate-delivery-order) for the next proposal and [dated evidence](../../current-state.md#laptop-follow-up) for completed checks.

| Section and five work items | Engineering days | Evidence required to advance |
|---|---:|---|
| [S1 · Speed up the two slow pages](../../roadmaps/delivery.md#s1-performance) | 7–12 | Equality comes first. Black-box tests must preserve every answer and hold, including the Apple cash block. Save before/after percentiles, query plans, request sizes and browser traces. A 60× isolated query result alone does not pass. |
| [S2 · Make Today a decision queue](../../roadmaps/delivery.md#s2-daily-workflow) | 8–13 | The user can identify high-priority exceptions, inspect the source and return without searching. Count real decisions and time separately from screen compression. Do not mark 257 items reviewed as a consequence of grouping. |
| [S3 · Review only what changed](../../roadmaps/delivery.md#s3-evidence) | 13–22 | Read-only replay of the four-company snapshot must preserve every exception and historical version. On labeled untouched cases, any material false suppression blocks auto-collapse. Until enough varied filings exist, keep comparison suggestions visible for review. |
| [S4 · Explain every valuation change](../../roadmaps/delivery.md#s4-models) | 17–29 | A reviewer can reproduce one eligible changed input end to end and see the precise reason for every remaining hold. Demonstrate at least one genuine-input success and one genuine hold. The correct Apple outcome may still be blocked. |
| [S5 · Follow earnings from filing to thesis](../../roadmaps/delivery.md#s5-monitoring) | 16–28 | Demonstrate release → filing → amendment on a permitted historical packet and a quiet interval. For the covered issuer-period, manually label all expected material developments and compare every output. Block unattended expansion on a missed critical event, an inaccessible source or a false all-clear. |
| [S6 · Reconcile the portfolio close](../../roadmaps/delivery.md#s6-portfolio) | 12–22 | On the example book, replay a complete and an incomplete session, reproduce the reconciliation independently, show a correction without mutating history and keep unsupported return comparisons unavailable. Actual account accuracy remains a separate qualification. |
| [S7 · Make learning earn its place](../../roadmaps/delivery.md#s7-machine-learning) | 12–21 | The stage passes when feedback, replay and fallback work even with zero labels. Enabling learned order is a separate gate. Publish comparisons against the better simple baseline and inspect every serious miss. Never claim investment performance from a relevance test. |
| [S8 · Make every update recoverable](../../roadmaps/delivery.md#s8-operations) | 11–20 | Simulate an interrupted upgrade, failed fetch and unavailable provider in isolation. Demonstrate deterministic recovery, a working signed-in journey and matching records. Keep switching and any destructive recovery under explicit operator control. |
| [S9 · Turn the screens into one workspace](../../roadmaps/delivery.md#s9-experience) | 12–22 | A user starting at Today can find a material change, verify a source, keep or revise an assumption, explain the portfolio implication and save a dated note. Repeat after a restart and with one source offline. Record what still required help. |

## Planning rule

Finish one section end to end. Use the [implementation map](../../code-map.md#delivery-starting-points) and the [task breakdown](../../roadmaps/delivery.md) for the requested section. Record the revision, data basis, changed behavior, tests, browser result, active limitations and recovery path. Separate source changes, isolated qualification, authorized installation and personal use. A successful build cannot substitute for an installed check. Keep a blocked section visible with the precise missing input and effect.

One engineer working serially on the current four-company USD example would need an estimated 15–25 engineering days through S2, 61–104 through S5 and 108–189 through S9. Reassess after S1 and S3. These estimates include tests and exclude time waiting for new filings, permission, provider access or personal labels. [Verification environments](../../execution-runbook.md#choose-the-right-environment) · [Scope and evidence](../../limitations.md#confirmed-scope-and-input-checklist)

### First section in practice

- Days 1–2. Freeze signed-in timings and expected results including the existing cash hold, revision limit and historical cutoff.
- Days 3–5. Compare the bounded query with the control. Check equality before performance on large and shared documents.
- Days 6–8. Reduce initial bytes. Test independent failures, late responses, cross-user separation and keyboard navigation.
- Days 9–10. Recheck warm and cold HTTP and browser results. Keep any uninstalled build labeled as a candidate. Allow extra days if the gate fails.

The ten-day example sits inside the S1 estimate. [Measured baseline](../../current-state.md#dated-validation) · [S1 work items](../../roadmaps/delivery.md#s1-performance)
