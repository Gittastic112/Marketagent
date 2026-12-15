# Marketagent

Marketagent is a local equity research workspace. Start with a question about a company, inspect the evidence, test valuation assumptions, compare portfolio exposure and record the reasoning behind your decision.

**[Open Today](http://localhost:3000) · [Research a company](docs/user-guide.md#from-an-idea-to-a-decision) · [Use the decision memo](docs/research/decision-memo.md) · [Find a guide](docs/README.md)**

| What you came to do | Start here |
|---|---|
| Investigate a new idea or revisit a holding | [16 research questions](docs/research/README.md) · [Worked example with Mock Data](docs/research/decision-memo.md#worked-example) |
| Set up a new installation | [Local configuration and sign-in](docs/local-development.md#first-time-configuration) |
| Maintain an existing installation | [Select the installed stack](docs/operations.md#select-the-installed-local-stack) · [Troubleshoot a fetch failure](docs/operations.md#when-the-app-reports-a-fetch-failure) |
| Give Codex a task | [Agent instructions](AGENTS.md#start-here) · [Handoff](docs/HANDOFF.md#next-work) · [Source and test owners](docs/code-map.md#route-a-domain-change) |
| Use the candidate case workflow | [Investment case design](docs/product-brief.md#proposed-investment-case) · [S10–S17 gates](docs/roadmaps/product-roadmap.md#immediate-delivery-order) · [Work items](docs/roadmaps/delivery.md#investment-case-work) |
| Check what works | [Feature register](docs/roadmaps/feature-register.md) · [Dated checks](docs/current-state.md#dated-validation) · [Known gaps](docs/limitations.md#investment-case-gaps) |

## Where work lives

- [Frontend](frontend/README.md) owns screens, actions and the browser client. [Unit tests](frontend/tests/) and [browser workflows](frontend/e2e/) run separately.
- [Backend](backend/README.md) owns the API, calculations, providers, workers, migrations and [behavior tests](backend/tests/).
- [Repository tools](scripts/README.md) check the project. [Backend commands](backend/scripts/README.md) operate on domain data. Check the documented side effects first.
- [Documentation](docs/README.md) leads to current guides. [Archived records](docs/archive/README.md) preserve earlier releases. The accepted demo score measures only the [agreed scope](docs/roadmaps/completion-tracker.md#milestone-board).

## Research workflows

The [installed laptop release](docs/current-state.md#december-15-laptop-activation) covers four selected companies. The example holdings are hypothetical. A fresh installation starts with its own database. The [candidate case workflow](docs/user-guide.md#investment-cases-in-the-new-laptop-build) connects these records. Its [source checks](docs/case-validation.md) are separate from installed release evidence.

1. **Capture and challenge.** Add a company to a research list. Open **Thesis → Decision journal** to compare your view with alternative explanations and record evidence on both sides.
2. **Check the source.** Start at **Today → Research workspace**. Verify the date, period and basis. A [chart pin](docs/user-guide.md#inspect-a-price-move-and-pin-a-thesis-note) preserves an observed price separately from your interpretation.
3. **Test a model.** [Review dated inputs](docs/user-guide.md#review-a-filing-and-valuation), inspect missing evidence and preview an estimate before confirming a new version.
4. **Compare and revisit.** Check the [portfolio basis](docs/user-guide.md#review-portfolio-and-macro-results), record your rationale and next test, then revisit saved notes or [eligible earnings checks](docs/reference/workflows.md#quarterly-monitoring).

## Development

The Next.js frontend calls a FastAPI backend. Calculations run in the backend and PostgreSQL stores research and review history. Docker Compose runs the local services. [Architecture](docs/architecture.md) · [Compose file guide](docker/README.md)

Find a feature's implementation and tests in the [code map](docs/code-map.md#route-a-domain-change). For a contribution, use the [contributor guide](.github/CONTRIBUTING.md) and [test environments](docs/execution-runbook.md#choose-the-right-environment). Remote checks are recorded in [GitHub Actions](https://github.com/Gittastic112/Marketagent/actions/workflows/ci.yml).

Keep credentials, private research databases and backups local. The repository has no project license. Third-party sources retain their own rights. [Security policy](.github/SECURITY.md) · [Data guide](data/README.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)
