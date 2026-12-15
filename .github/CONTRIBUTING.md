# Contributing

Use [setup](../docs/local-development.md) for a new installation. For existing work, read the [handoff](../docs/HANDOFF.md#next-work) and find the [domain owner](../docs/code-map.md#route-a-domain-change). Agents follow [AGENTS.md](../AGENTS.md#start-here) and the nearest nested rules. Use the [delivery index](../docs/roadmaps/README.md) only when a plan item is relevant.

## Make a change

1. Inspect Git status and preserve existing edits and untracked files.
2. Find the owning route, contract, service, callers, and tests in the code map.
3. Make a focused change. Keep public imports, review gates, ownership checks,
   provenance, and missing/zero distinctions intact.
4. Run the relevant [verification commands](../docs/execution-runbook.md).
   Use isolated tests; do not point fixtures at a user's database.
5. Update the current document that owns the changed behavior.
6. Describe the problem, resulting behavior, validation, and remaining limits.

Use branches prefixed `codex/` for agent work. Do not bundle unrelated changes,
generated reports, copied helper packages, credentials, or user databases.
Dependency changes need a concrete reason and matching lockfile review.

## Documentation

[The documentation index](../docs/README.md) assigns one owner per concern.
Keep setup, validation, operations, product status, and limitations separate.
Use the [planning index](../docs/roadmaps/README.md) to match a section to its gate, tasks and tests.
Keep the [analyst guide](../docs/research/README.md) free of personal records.
Archive prior results with dated links and preserve active anchors.
Run `python3 -m unittest scripts.test_check_docs` and
`python3 scripts/check_docs.py` after edits. Add new HTTP modules to the
[API map](../docs/reference/api-map.md), and new commands to the owning
[root](../scripts/README.md) or [backend](../backend/scripts/README.md) guide.

## Data and security

Source corpora and review receipts are evidence, not disposable fixtures.
See the [data guide](../data/README.md) before changing datasets.
Report sensitive security findings privately as described in
[SECURITY.md](SECURITY.md). No contribution authorizes public deployment,
financial recommendations, or disclosure of private research.
