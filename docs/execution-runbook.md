# Execution Runbook

Development and validation commands. Run from the repository root unless a
different directory is stated. [Local setup](local-development.md) owns first
installation; [Operations](operations.md) owns existing-stack, provider, credential,
and recovery commands. Historical results remain in [Current State](current-state.md).

## Start a change

Read [the handoff](HANDOFF.md), nearest AGENTS.md, the matching [code-map](code-map.md)
row and relevant current reference. Inspect status and actual owning code. State a
bounded plan, add tests where practical, preserve user changes, and report
verified scope. Use [local setup](local-development.md) for first-time login
and environment configuration. Never print secrets.

## Choose the right environment

The [Compose file guide](../docker/README.md) maps all six definitions. Only the
dev file extends the normal app; test, tools, E2E, and recovery run independently.

| Purpose | Environment |
|---|---|
| Normal application | docker-compose.yml, production images, persistent user database |
| Edited-source backend tests | docker-compose.test.yml, network disabled, disposable SQLite, read-only source/data mounts |
| Repository/recovery script tests | docker-compose.tools.yml, Git/shasum, network disabled, read-only source, executable temporary fixture scripts; no Docker socket |
| Hot-reload development | docker-compose.yml plus docker-compose.dev.yml |
| Browser/release verification | Separate disposable project using docker-compose.e2e.yml |
| Backup/restore rehearsal | Separate disposable database/backend using docker-compose.recovery.yml; follow [Operations](operations.md) |
| Genuine-input portfolio proof | User's real, reviewed data; never replace with Mock Data |

The normal backend image does not mount source. Running pytest in an existing
container can test old code. The frontend production image has no compiler or
test runner. Building images alone does not replace running containers.
The backend runtime target now also excludes pytest and backend/tests. Unit/E2E
Compose explicitly select the test target. Supported Linux/Python 3.14 environments
install backend/requirements-test.lock with `--require-hashes`; requirements.lock
is runtime-only. The `.txt` files declare direct dependencies; Docker installs locks.

The [adapter guide](adapters/README.md) owns optional analysis/table profiles and a
separate OCR interpreter. The lock checker verifies their pins and compatibility.
CI installs analysis/table profiles for network-disabled adapter tests and checks
the generated OpenAPI/TypeScript pair. OCR models are not downloaded in tests.
For host verification, set `PYTHONPATH` to the absolute backend directory; some
existing subprocess tests intentionally rely on that explicit runtime setting.

## Dependency and container updates

Edit direct requirements intentionally, then regenerate locks with Python 3.14,
pip 25.3 and pip-tools 7.5.2 in a disposable environment. Existing locks preserve
versions unless the requested change requires one; review every version/hash diff.
GitHub reads the requirements text files in isolation. Supply the runtime lock
as a compiler constraint for the test, analysis and table profiles so those
manifests remain readable without generated files. Run these commands from
the backend directory.

~~~bash
pip-compile --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host --no-header --no-annotate -o requirements.lock requirements.txt
pip-compile --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host --no-header --no-annotate -c requirements.lock -o requirements-test.lock requirements-test.txt
pip-compile --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host --no-header --no-annotate -c requirements.lock -o requirements-adapters.lock requirements-adapters.txt
pip-compile --generate-hashes --strip-extras --no-emit-index-url --no-emit-trusted-host --no-header --no-annotate -c requirements.lock -o requirements-extraction.lock requirements-extraction.txt
~~~

From the root, run `python3 scripts/check_dependency_locks.py`, the backend suite,
dependency audits and affected browser workflows. Frontend uses `npm ci` with its
existing lockfile. CI action SHAs and Python/Node/PostgreSQL image digests are pinned;
review updated official references rather than replacing them with floating tags.
The backend, frontend and PostgreSQL Dockerfiles freeze signed Debian security
packages to a dated snapshot. Advance all three snapshots together, retain signature
checking, fail incomplete updates, and rebuild all images before claiming fixes are
installed. PostgreSQL's build keeps its pinned version-16 binaries and excludes the
rolling PGDG repository from OS updates. Build it with the normal Compose project;
the browser and recovery projects use the same Dockerfile.
The backup verifier defaults to the immutable image ID of the selected running
database, so a moving local tag cannot silently choose a different build.
RECOVERY_POSTGRES_IMAGE remains an explicit override. Ambiguous database service
selection fails before a verifier starts.

Scan explicitly selected built runtime images, with Python 3 and Docker available:

~~~bash
bash scripts/scan_container_images.sh backend-image:tag frontend-image:tag postgres-image:tag
~~~

The pinned scanner receives only exported images, not the source directory or
Docker socket. Complete JSON package inventories stay in output/security/container-scan;
CI uploads them. Scanner databases and image exports share a temporary directory
that is removed on success or failure; JSON reports remain outside it. The gate
rejects missing OS inventories and available HIGH/CRITICAL
fixes. Unfixed findings remain visible and require review, including vendor severity
differences. The optional stopped admin image and host Docker are separate checks.

Before normal rollout, record current image IDs and retain one temporary predecessor
for each changed service under the [retention policy](operations.md#essential-retention-policy).
Application-only changes reuse a compatible verified recovery set; docs/UI edits
do not create a new database dump. Schema/engine/substantial data changes need a
verified pre-change recovery basis and the applicable migration/restore checks in
an authorised isolated environment. Do not create a new dataset to bypass a scope
restriction. Recreate only intended services,
preserving the stopped source worker and persistent volumes; verify readiness, browser
behavior and idle use. Also verify `docker compose ps --all` and ordinary backup
commands select the actual current containers. Compose discovery requires its
configuration label; a healthy manually created container alone is insufficient.
Keep the image needed for active rollback, not a permanently stopped container or
duplicate Compose stack. Release that predecessor after scoped verification; preserve
persistent user volumes. Application rollback selects the retained image. Database
rollback must respect migration and PostgreSQL compatibility; never attach a data
directory to an older incompatible major or overwrite normal data for a test.

## Focused and full source verification

The frontend unit runner discovers `frontend/tests/*.test.ts`. Keep its fixtures and helpers under [tests](../frontend/tests/) so the runtime library contains only application code. From the frontend directory, run a single case with `node --experimental-strip-types --test tests/financial-evidence.test.ts`. For all tests, use the frontend working directory or the isolated runner below. [Browser journeys](../frontend/e2e/) have separate setup.

Backend, using edited source and repository workbook fixtures without normal
database settings or network access:

~~~bash
docker compose --env-file /dev/null -f docker-compose.test.yml build backend-tests
docker compose --env-file /dev/null -f docker-compose.test.yml run --rm backend-tests pytest -q -p no:cacheprovider backend/tests/test_schema_boundaries.py
docker compose --env-file /dev/null -f docker-compose.test.yml run --rm backend-tests
docker compose --env-file /dev/null -f docker-compose.test.yml run --rm --build frontend-tests
~~~

On laptops with limited Docker memory, run builds, browser tests and timings separately. If the full backend runner hangs after reporting its total, split the same suite into sequential processes by test file. Include the adapter and integration directories. Check every process exit, report skips separately and compare the sum to the full collection. A printed total alone cannot confirm a clean exit.

Replace the focused test path with the behavior being changed. Tests use their
isolated database fixtures, not normal portfolio rows. The default database is
also disposable SQLite inside the container; PostgreSQL-specific browser/migration
checks require the separate disposable runtime below. Inspect test setup before
running an unfamiliar manual script. Do not collect root debug scripts as tests.
The explicit empty environment file prevents Compose from reading the root .env
for these isolated definitions. It does not authorize reading protected files or
substituting empty settings into the normal runtime.

The disposable runners remove their project-created images during teardown. Named shared images and the normal installation are outside that cleanup. The baseline runs frontend unit and type checks in the builder. Browser flows use the standalone runtime.

The browser runner executes `backend/tests/integration/test_ingestion_postgres.py` and `backend/tests/integration/test_legacy_preservation_postgres.py` against its disposable PostgreSQL database. It proves row/advisory locking that
SQLite cannot exercise. The test requires `INGESTION_TEST_DATABASE_URL`, rejects
database names without the `_e2e` suffix, and allocates/removes only its own random
schema. Checks cover ingestion locks, review writers, competing saved
valuation versions and durable daily-brief worker claims. The default offline backend suite skips them; a skip is not
concurrency proof. Never point this variable at the normal database.

The optional `backend/tests/e2e_research_app.py` browser fixture delays one exact
Mock Data research message beyond 15 seconds. It requires `APP_ENV=test`, explicit
`AI_DEMO_MODE=true` and an `_e2e` database. In that isolated backend use
`uvicorn e2e_research_app:app` with the fixture directory on `PYTHONPATH`, then set
`E2E_DELAYED_RESEARCH=true` for `frontend/e2e/review-recovery.spec.ts`.
The fixture is excluded from the application image. A normal browser run skips
three provider-backed cases (lost response, narrative origin and latency). Run
those separately with this fixture; keep unconfigured-provider browser checks on
the ordinary backend with no provider or demo mode. Neither environment establishes
live-provider delivery or latency.

Critical frontend/backend contracts are checked in both suites. For an intentional
wire change, regenerate the manifest using the backend dependencies, review its
diff, then run both suites. The normal check never rewrites the manifest:

~~~bash
PYTHONPATH=backend python3 scripts/check_api_contracts.py
PYTHONPATH=backend python3 scripts/check_api_contracts.py --write
~~~

The maintained coverage list lives in that script. Retired one-off recipes and
their local preservation inventory live under scripts/retired; they are excluded
from Git/Docker runtime inputs and must not be used as operational commands.

Frontend, from frontend:

~~~bash
npm test
npm run typecheck
~~~

Production builds, from root. Replace the example tag with an unused release tag;
keep currently installed tags and tags assigned to an active rollback role intact:

~~~bash
release_tag=review-YYYYMMDD-N
docker build -f backend/Dockerfile -t "market-intelligence-backend:$release_tag" .
docker build -t "market-intelligence-frontend:$release_tag" frontend
docker build -t "market-intelligence-postgres:$release_tag" docker/postgres
~~~

After validation, a new deployment selects these reviewed images in its runtime
override. Restarting the installed stack does not deploy changed source files.

Host frontend builds may lack the macOS SWC native package. The Docker production
build is the supported build gate. Do not weaken .env exclusions to make a build
pass. Use Node 24 and the checked-in package-lock.json; do not upgrade dependencies
as a side effect of refactoring.

Documentation and repository static checks, from root:

~~~bash
python3 -m unittest scripts.test_check_docs scripts.test_check_secrets scripts.test_local_compose scripts.test_backup_workflow scripts.test_recovery_metadata scripts.test_release_guard scripts.test_dependency_locks scripts.test_container_scan
python3 scripts/check_dependency_locks.py
python3 scripts/check_docs.py
python3 scripts/check_secrets.py
python3 scripts/validate_project_skills.py
bash scripts/test_workstream_ownership.sh
bash scripts/check_workstream_ownership.sh
git diff --check
~~~

If the system runtime is missing or sandbox-blocked, use an available approved
runtime or record the exact gate as not run. Never infer a clean Git status,
weaken checks, install developer tools or alter security settings merely to make
a documentation task pass. Read denied secret files through no alternate tool.

The maintained tooling image supports repository and fake-Docker recovery checks
without installing Git/Perl/Python on the host. Use an empty environment file to
prevent Compose from loading normal credentials:

~~~bash
docker compose --env-file /dev/null -f docker-compose.tools.yml build repo-checks
docker compose --env-file /dev/null -f docker-compose.tools.yml run --rm repo-checks
docker compose --env-file /dev/null -f docker-compose.tools.yml run --rm repo-checks python scripts/check_docs.py
~~~

The image build needs package-download access. Checks run network-disabled and
read-only; only /tmp is writable/executable because recovery fixtures generate a
fake Docker command there. No real Docker socket or database is mounted. Passing
these script tests does not prove a populated database restore or off-device recovery.

Knowledge-base changes additionally require its AGENTS.md workflow and:

~~~bash
python3 damodaran_knowledge_base_v1/tools/audit_kb.py
python3 -m unittest discover -s damodaran_knowledge_base_v1/tools -p 'test_audit_kb.py' -q
~~~

## Parallel workstream checks

The [workstream design](workstreams/plan.md) retains the batch design. Its
[manifest](workstreams/ownership.tsv) reserves exact files/new trees; unlisted
paths are frozen. Validate the allocation without needing Git/Python/Docker:

~~~bash
bash scripts/test_workstream_ownership.sh
bash scripts/check_workstream_ownership.sh
~~~

Before handoff, use a separate worktree based on the coordinator's recorded
baseline. Replace the placeholder and owner below. Both tracked differences
(including deletions and both sides of renames) and untracked paths are checked:

~~~bash
(
  set -e
  KN_WORKSTREAM_BASE='<recorded-baseline-commit>'
  KN_WORKSTREAM_PATHS=$(mktemp)
  trap 'rm -f "$KN_WORKSTREAM_PATHS"' EXIT
  git -c core.quotePath=false diff --name-only --no-renames "$KN_WORKSTREAM_BASE" -- > "$KN_WORKSTREAM_PATHS"
  git -c core.quotePath=false ls-files --others --exclude-standard >> "$KN_WORKSTREAM_PATHS"
  bash scripts/check_workstream_ownership.sh --owner W1 --paths "$KN_WORKSTREAM_PATHS"
)
~~~

Any failed collection or ownership command stops that block. Do not omit
unassigned paths to obtain a pass. The guard consumes
literal relative paths, one per line; unusual quoted/newline names fail closed.
Ignored/generated files are not a permission loophole: use only isolated test
outputs, never normal data or another agent's build directories. In a shared dirty
checkout, have the coordinator attribute prior changes first; a full baseline diff
cannot distinguish authors. Prefer separate worktrees for this batch.

Each agent owns only its manifest paths and evidence tree. Contract changes,
central docs, test infrastructure and migrations use the plan's coordinator
procedure. A boundary failure does not authorize editing a neighbor's test.

Browser, release and recovery runners allocate unique owned Compose projects.
Browser/release runners reject existing containers, networks or volumes before
startup and recheck after builds. Cleanup is enabled only when their own creation
begins; preflight failures never delete a pre-existing project. Release unit tests
also get a separate project. Failure and interrupt exit codes remain visible.
The coordinator still serializes shared image builds and reserves free default
ports, or supplies explicit overrides. Unique projects do not isolate shared image
tags or occupied host ports. Frontend build/test outputs need separate worktrees.
Before installing an image, give it a unique release tag and verify that tag resolves
to the recorded image ID. Never rebuild or retag a release name used by a running
or retained rollback container. With Docker's containerd image store, replacing the
last tag can make an intermediate image ID unresolvable even while its container
snapshot still starts. Preserve that intact container; do not delete it while
attempting to recover image metadata. Preflight the new tagged image before stopping
the old service, then verify settings, localhost ports and data after replacement.

## Reproduce the Financials and Valuation benchmark

The [S1 gate](roadmaps/product-roadmap.md#installed-laptop-scope) covers the signed-in Apple review and saved model. Use two successive local production builds against the same frozen, read-only four-company copy with the same test owner, dates and retained cash hold. Keep workers off, use disposable credentials, restrict network access and leave personal services alone.

1. In a test API process with `APP_ENV=test` and an independently enforced read-only database, run `uvicorn performance_probe:create_probe --factory --host 127.0.0.1 --port 8000` with `backend` and `backend/tests` on the Python path. The [probe](../backend/tests/performance_probe.py) records GET route templates, opaque request IDs, query counts, SQL cursor time, framework serialization time, response bytes and total milliseconds. Retain only the JSON part of lines beginning with `PROFILE `. It modifies instrumentation in that test process only.
2. Wait for readiness. Serve the production frontend at loopback port 3000 in the same isolated network. From `frontend`, supply the isolated session's local login variables and a Playwright Chromium installation. Set `CHROMIUM_PATH` for a system Chromium. The [runner](../frontend/scripts/research-latency.mjs) signs in through the UI and keeps cookies in memory.
3. Run each build's comparison on the same New York date. Compare all twelve digests line by line. A changed answer or lost cash hold blocks qualification. Run the timing commands without other test loads. Run the journey checks on the candidate.

~~~bash
node scripts/research-latency.mjs 0 0 1440 compare
node scripts/research-latency.mjs 30 5 1440
sleep 65
node scripts/research-latency.mjs 30 5 390
sleep 65
node scripts/research-latency.mjs 0 0 1440 journey
node scripts/research-latency.mjs 0 0 390 journey
~~~

Separate batches by at least one quiet minute. Both pages read the same issuer route. Two fast batches together can exceed the normal per-path allowance of 100 requests per minute. Preserve a 429 as an unavailable trial, let the limit reset and repeat the complete batch with the same settings. Never relax the limiter for the benchmark.

Separate five fresh browser launches from 30 warm trials per route. Exclude the single warmup. Cold refers to the browser process only. Use the median and nearest-rank p95. HTTP ends at the last response byte. Usable means a visible enabled review control or model disclosure. The later ready measurement includes the impact and selected result checks on Valuation. Preserve failures separately. Keep only sanitized timing traces, counts, digests and plans without parameters in ignored local output. Never retain login state, screenshots or response bodies from the personal-data copy.

Use the [PostgreSQL scale fixture](../backend/tests/integration/test_ingestion_postgres.py) to check shared-document overflow at 20 and 100 synthetic issuers. Run the [financial review](../frontend/e2e/financial-review-recovery.spec.ts), [PDF](../frontend/e2e/pdf-review-promotion.spec.ts) and [valuation](../frontend/e2e/valuation-draft.spec.ts) workflows against a fresh writable Mock Data project. Roll back a trial by stopping its application processes and selecting the prior build. S1 requires no schema or record changes.

## Browser and release gates

Run `npm audit --audit-level=moderate` in `frontend`. For Python, use a disposable
Python 3.14 environment and the exact `pip-audit` version and commands from the
[dependency audit job](../.github/workflows/ci.yml). It checks the resolved test
lock with hashes and the pinned adapter, extraction and OCR profiles. These jobs
send package metadata to the advisory services. The runtime image check above
also examines installed operating-system packages. Record the scan date, image
or lock identity and findings. Rebuild and repeat the affected behavioral tests
when a dependency changes.

From root, with frontend test dependencies installed:

~~~bash
./scripts/run_browser_workflows.sh valuation-draft.spec.ts
./scripts/run_browser_workflows.sh daily-brief-runtime-smoke.spec.ts
./scripts/run_browser_workflows.sh portfolio-runtime-smoke.spec.ts
./scripts/run_browser_workflows.sh accessibility-responsive.spec.ts route-details.spec.ts
./scripts/verify_release_baseline.sh
~~~

These launch separate disposable projects. Read their cleanup targets before
running. Browser ports default to 13000/18000, not the normal 3000/8000 stack.
The browser runner supplies disposable authentication defaults; explicitly exported
test credentials override them. Compose uses `/dev/null` as its environment file,
and Playwright never loads the repository's private settings. Direct Playwright
invocations must receive their test credentials through the process environment;
their default target is also port 13000. The runner checks occupied ports before
cleanup and uses only the installed Playwright package, without downloading one.
Fixture mutations send the signed-in page's Origin. A container browser base URL
must match the disposable frontend's NEXTAUTH_URL host and port. Keep the app's
host/Origin guards intact. Use loopback or HTTPS so browser cryptography remains
available. A container runner can share the disposable frontend's network namespace
and use its loopback address; do not disable browser security to trust an HTTP hostname.
If shared filesystem trace folders fail, write artifacts
inside the test container and copy completed results to output/playwright. Use
explicit disposable credentials and staged source; do not read protected env files.
On macOS, source bindings and artifact writes can also add validation overhead.
Use a backend image built from the verified source, copy the browser tests into
the runner, and export artifacts after execution. Record the image/source identity
and retain earlier failures; this does not justify increasing route time budgets.
The browser helper signs in once per worker and reuses cookies in fresh contexts;
it does not disable or raise the normal sign-in throttle. Seed a fresh disposable
database before each full run, because some workflow fixtures use fixed identities.
Use E2E_FRONTEND_PORT and E2E_BACKEND_PORT only when those ports are occupied.
Do not run two invocations against the same disposable project concurrently.
The browser script builds the final standalone frontend image and runs its packaged `node server.js` entry point. Set `E2E_BROWSER=firefox` or `E2E_BROWSER=webkit` to exercise another installed Playwright browser.
Both Compose definitions bind published ports to 127.0.0.1. Check the actual
runtime bindings; previously created containers retain their old configuration.

The page matrix exercises all 52 page routes at 1440px and 390px, including Advanced and Research Lab. It saves screenshots and
route-measurements.json under each test's output directory, including failures.
CI retains passing and failing browser evidence for seven days. This is rendered
page/selected-workflow proof, not every control/state or cold-start/load certification.
Each route has a 15-second readiness budget. Core routes run in groups of five so a slow group leaves independent measurements for the remaining routes.
On small Docker VMs, complete image builds first. Run browser timing, backend extraction tests and cold/warm profiling in separate windows. Concurrent work exhausted the initial group budget on the December 6 local run.

After a browser runner stops unexpectedly, save the completed case titles, individual route measurements and failure diagnostics before removing its container. Compare the completed cases with the suite’s full list for the same images, test source and fixture. A retained test volume can reopen saved evidence. Cases that create fixed company or document names need the original clean seed in the temporary browser profile for a second execution. Resume outstanding cases after verifying their expected starting records. Record any skipped or separately gated cases explicitly. On December 7 the runner resumed after 36 recorded passes. One ambiguous test selector was corrected and its case replayed. The final record covers all 112 ordinary workflows and three separately enabled recovery cases. [Interruption, repair and final results](../data/reviews/production-browser-matrix-20261206.json)
Stop completed disposable test services before installing the verified application images.
Resource-limit failures remain failures, and must pass a serial rerun without
raising the parser or route budgets.

The release script builds, migrates a fresh PostgreSQL database, checks readiness,
and runs backend/frontend/type/static checks. Backend unit tests use the separate
network-disabled test service with read-only reference files. Frontend source
guards receive a read-only repository through REPOSITORY_ROOT; these files stay
out of the normal frontend image. It is not the genuine-input
portfolio smoke. Screenshots and traces belong in output/playwright.

## Completion and documentation

For documentation changes, run the [documentation checks](AGENTS.md) from the repository root. They cover links, heading anchors, paths from the docs index and source inventories. Use the [supported environment](#choose-the-right-environment) if host Python or Git is unavailable. A documentation update needs no application rebuild or new data backup. Check release claims against their dated evidence and control names against the owning page.

Report changed files, tests, manual checks, remaining risks and next work.
Distinguish source checks, image builds, isolated fixtures and genuine-input
evidence. Keep the full test count in [current state](current-state.md), precise
proof in archive/checkpoints/YYYY, and unresolved gaps in the
[single ledger](limitations.md).

Update the roadmap only when priorities change and the feature register only
when capability status changes. Replace the short handoff; do not append history.

CI starts on pull requests, pushes to the default branch main,
and all tags. Feature branches run when a pull request opens, avoiding duplicate
branch-push builds. Keep the branch filter aligned if the default branch changes.

The repository-checks job always runs documentation, credential-pattern,
dependency-lock, ownership, and tooling checks. It compares the entire event
range, including every commit in a push and both paths of a rename. Recognized
Markdown-only changes skip the five expensive application, browser, dependency,
container, and recovery jobs. Unknown paths, unavailable comparisons, empty
comparisons, workflow/configuration changes, and tags require all five.

The final ci-result job must pass. It rejects failed/cancelled/missing checks and
unexpected skips. If configuring branch protection, require ci-result so an
intentional documentation-only skip is not confused with an incomplete build.
The selector and result gate are tested with:
`python3 -m unittest scripts.test_ci_scope`.
Scanner lifecycle fixtures use
`python3 -m unittest scripts.test_scan_container_workflow`.
These tests need Python and Git, but no Docker, credentials, or network.

Upstream package-download failures remain failures and may be retried without
changing pins.

Image-build APT commands use 30-second HTTP/HTTPS connection/data timeouts.
The frontend disables HTTP retries until APT 2.6.2 is installed; PostgreSQL checks
APT 3.0.4 before bootstrapping certificates. Signed-package checks remain enabled,
then sources switch to HTTPS. Patched APT and existing HTTPS paths retain three
per-file retries. This addresses [CVE-2026-109518](https://security-tracker.debian.org/tracker/CVE-2026-109518).
The three builds now request the December 6, 18:00 UTC Debian snapshot. Its signed
package indexes supply the OpenSSL and zstd updates for trixie, Kerberos for the
database image, and PAM, zstd and zlib for bookworm. PostgreSQL's build checks
the server, dump and restore binaries against their hashes before the OS upgrade.
Use the actual rebuilt image scans to establish coverage. CI also has a separate
whole-job timeout. [Debian snapshot selection](https://snapshot.debian.org/) · [APT transport timeouts](https://manpages.debian.org/trixie/apt/apt-transport-http.1.en.html)

## Verify the Today inbox

Use a disposable PostgreSQL copy migrated through `ae05reviewpos`. Keep the personal stack separate. Use read-only credentials for the replay. Run [the read-only probe](../backend/tests/review_probe.py) with `PYTHONPATH=backend python3 backend/tests/review_probe.py` against the disposable copy with the `_e2e` database suffix. On the December 14 four-company copy, compare an unpaged union of record identities from the legacy endpoint with both views of `/review-queue?state=needs_review`. Follow each view's own cursor. Require identical sets and lengths across all pages and verify the group member counts. See the [queue contract](reference/workflows.md#review-inbox).

In the isolated browser environment used for S1, run [the signed-in inbox exercise](../frontend/scripts/research-inbox.mjs) with laptop width `1440` as its first argument. It expects the frozen membership and signs in on loopback. It opens two different conflicts, verifies the requested candidate's retained source, returns to the same view and emits timings and counts only. It also previews all four matched batches, checks Apple exclusions and cancels each preview. The disposable write test uses E2EDESK separately from the E2EBATCH Financials fixture. Repeated paths include browser history transitions. Hidden categories count absent conflict, thesis and alert categories on page one.

On a fresh writable Mock Data installation run [financial review recovery](../frontend/e2e/financial-review-recovery.spec.ts) including two tabs, keyboard focus and double confirmation. Run [batch tests](../backend/tests/test_financial_review_batch.py), [inbox tests](../backend/tests/test_review_queue.py), PostgreSQL writers and both contract suites. Keep any failed first attempts with the results.

## Verify filing evidence history

Use the same isolated four-company test database as the inbox replay, migrated to `af06receipts` with no personal receipts. Run `PYTHONPATH=backend python3 backend/tests/review_probe.py --evidence`. It opens a read-only repeatable transaction. The check compares every candidate and its original triage class, checks all related pointers and requires zero inferred approvals. See the [review rules](reference/workflows.md#private-evidence-decisions).

For writable tests use a separate disposable PostgreSQL copy. [Comparison fixtures](../backend/tests/test_fact_comparison.py) test unit, scope, precision and contributor ambiguity. [Replay cases](../backend/tests/test_financial_review_batch.py) exercise the selection limit, anonymous legacy status, owner checks, stale commands, amended disclosures, historical cutoffs and corrections. In [the browser test](../frontend/e2e/financial-receipts.spec.ts), use the E2EDIFF Mock Data issuer. Save a private retain decision, reopen from a fresh page and verify rejection of a stale save. Compare the shared queue count before and after.

Exercise both [financial review races](../frontend/e2e/financial-review-recovery.spec.ts). Change a figure after reading the index but before fetching the details. The table must withhold the stale page and disable promotion until reload. In a separate case reopen the inspected correction, check the value and enabled action, then change it from a second client. Require the server to reject the stale selection. Neither case may create a financial period before inspection of the new version.

To check restart recovery, use two separate test processes with the same isolated database. In the first, extract a Mock Data original, retain it, then repeat extraction. Expect one personal receipt and zero new candidates on repeat. In a fresh process verify the decision, reopen it, retain the original again and introduce an amendment with a different accession. Repeat that extraction. Require two distinct candidates flagged for comparison and exactly three original receipts with a continuous supersession chain after a further restart. The new candidate must have zero receipts.

## Verify a sourced model change

On the isolated PostgreSQL copy run `PYTHONPATH=backend python3 backend/tests/review_probe.py --models`. It requires the frozen model and verifies every coverage row, the explicit cash instant, the debt residual, the cash-flow sign and the preview without writing. Run the [context](../backend/tests/test_filing_balance_context.py), [bridge](../backend/tests/test_input_bridges.py) and [version](../backend/tests/test_valuation_preview.py) tests.

With a model history already loaded, verify that an ineligible change leaves both the visible list and persisted version count unchanged before rollback. [Model history regression](../backend/tests/test_assumption_version_integrity.py) · [Concurrent saves and retries](../backend/tests/integration/test_ingestion_postgres.py)

For the signed-in journey, use a **separate writable disposable copy**. Check the target database name and original assumption checksum. Follow [the change workflow](reference/workflows.md#sourced-valuation-changes). Verify that the first preview and cancellation leave the assumptions response unchanged. Select only the narrower cash candidate and save the isolated exercise with a reason. Check that exactly one version was added, the original checksum is unchanged and the receipt's source, currency, rates, isolated change and residual reproduce the difference in saved per-share outputs. Restart the test app and select the historical version. Never replay the save step against the personal installation.

## Verify quarterly monitoring

Run `pytest -q backend/tests/test_earnings_monitor.py backend/tests/test_valuation_source_refresh.py backend/tests/test_sec_ingestion.py` and the laptop workflow `earnings.spec.ts` against an isolated migrated database. Compare the output with the [dated labels](reference/workflows.md#historical-earnings-packet). Require the quiet replay to produce zero new receipts, non-reliance to suspend a conclusion and the amendment to change exactly three figures. Check that a timeout preserves the last valid check, never yields a clear result and only allows a delayed retry.

For comparative releases, repeat the offline test with the earlier year first, separate month and year rows, adjacent year-to-date numbers and an exhibit link split across multiple anchors. Reject ambiguous columns, mixed currency, conflicting totals and non-GAAP headers. Check that a successful reparse keeps the earlier failed receipt visible at its original cutoff, links both readings and leaves no duplicate on the next run. An issuer that omits gross profit must still show that gap. Run live checks only for issuers the user has selected.

For the frozen 46-document snapshot, independently label IDs 42, 44 and 46 as distinct formal reports. Inspect Items on 40, 43, 45, 47, 48 and 50 separately. The other 37 are outside this SEC quarterly scope, including a manual release summary. On a writable copy only, link stored 10-Qs, save a draft per holding, restart, repeat and compare receipt counts and the original Daily Brief history.

## Verify the portfolio close

Run `pytest -q backend/tests/test_session_close.py backend/tests/test_portfolio_replay.py backend/tests/test_portfolio_research_inputs_qualification.py` and the `session-close.spec.ts` and `portfolio-runtime-smoke.spec.ts` laptop workflows. On the isolated hypothetical book, sum the four recorded purchases at their December 10 and 11 prices and add remaining cash from deposits less each six-place purchase amount. Compare the original sessions, a December 11 cutoff before the quotes arrived and a December 14 cutoff after arrival. Export and save the December 11 proposal. Inject a **Mock Data** corrected price only on a separate writable fixture, repeat and verify both proposal versions and unchanged historical checksums. Never correct a personal quote for testing.

## Verify an investment case

**S10–S17 verification.** The [current manual workflow](user-guide.md#from-an-idea-to-a-decision) provides the baseline. Use the [starting files](code-map.md#investment-case-starting-points), [section tasks](roadmaps/delivery.md#s10-first-investment-case) and [test environments](#choose-the-right-environment). Add automated coverage alongside existing journal, list, workspace and portfolio tests. Run the [case journey](../frontend/e2e/investment-cases.spec.ts) and [backend tests](../backend/tests/test_investment_cases.py).

The unowned journeys use Mock Data. The later signed-in examples need a disposable PostgreSQL restore with the December 15 four-company fixtures, portfolio 2, Apple annual disclosures and saved version 14. Keep external networking and workers off. Run the full spec serially. A skipped fixture cannot qualify the corresponding section. Check the [per-section record](case-validation.md) for the evidence and limits.

| Scenario | Setup and action | Evidence required |
|---|---|---|
| Unowned idea | Isolated **Mock Data** issuer, no position or model. Capture a question, then pass with a reason. | Time to pass under two minutes is a proposed usability target. Count entries. Confirm zero new holdings, promotions, external requests and model writes. |
| Waiting | Save a watch condition and date. Interrupt confirmation and retry. Return after the deadline, then refresh twice. | One decision and one due item, unchanged first snapshot, no duplicate or automatic external enrollment. |
| Existing position | Use a read-only restore for baseline checks and a disposable copy for edits. Reopen a case with a cash discrepancy. Include unrelated historical evidence recorded later. | The unresolved question takes priority unless a deep link names an exact source. Inspect evidence within two selections. Retain old values, active cutoff, filter and keyboard focus on return. |
| Evidence and judgment | Insert an amendment, a wrong-period value, a missing source and an unchanged replay. Try a stale preview and a second user. | Affected items reopen once. Missing and zero stay distinct. Cross-owner reads and writes fail. No default judgment. Review and promotion remain separate. |
| Reproducibility | Save a decision, then change model, evidence, price and portfolio in the isolated copy, restart and reopen. | Reconstruct the exact earlier decision, including dates, references, limits and selected alternative. Show later changes separately. Validate export when S15 is implemented. |

Use signed-in laptop browsers at 1,280 and 1,440 pixels. Check keyboard navigation, zoom, loading, empty, stale, unavailable, error recovery and return paths. Compare equivalent inputs for time, repeated entries and omissions. Record scenario, build, dataset basis, checks, blockers and actual observations. Keep automated results separate from the [personal study](#verify-the-laptop-workspace). Update the [research instructions](research/README.md), [feature register](roadmaps/feature-register.md), [limitations](limitations.md) and [current state](current-state.md#dated-validation) only as evidence warrants.

## Verify the laptop workspace

Run `pytest -q backend/tests/test_workspace.py backend/tests/test_release_status.py backend/tests/test_session_close.py backend/tests/test_research_lists.py` in the backend test environment. Include the full migration and PostgreSQL suite for schema changes. Run frontend unit tests, adapter checks, typecheck and production build. In the signed-in isolated browser harness select `e2e/workspace.spec.ts`, `e2e/release.spec.ts`, `e2e/earnings.spec.ts` and `e2e/session-close.spec.ts`. Use the exact path for workspace tests so the separate model-research suite is not selected by substring. Include the laptop chart source test in `e2e/price-timeline.spec.ts`. On a memory-constrained laptop, finish backend validation before launching browser workflows. Preserve PDF resource limits.

On a disposable populated database follow [the laptop journey](reference/workflows.md#dated-research-on-a-laptop), reopen the saved edition after restarting both app services, interrupt one source read and one note confirmation, then retry. Verify exactly one new note for the request, no changed assumptions and zero ledger residual on the qualified date. Vary the date, issuer, focus, window width and zoom. Test stale, private and unavailable sources.

Only a consenting owner can supply the five personal research days. Use **View local study** to compare runs with equivalent inputs. On the candidate, use **Mark first material issue** during the timed task. Check the elapsed time after a reload, retry an interrupted submission and verify that it counts once. Record misses, outcomes, interruptions, repeated decisions and needed help. Verify the remaining task list and distinct completed personal UTC dates against the ledger. Check lost work, silent decisions and inaccessible actions individually. Never count automated, replay or assisted sessions as genuine use.

## Verify release recovery

Run `python3 -m unittest scripts.test_release_guard scripts.test_recovery_metadata` at the root. Use the test PostgreSQL service for `pytest -q backend/tests/test_release_status.py backend/tests/test_runtime_readiness.py backend/tests/integration/test_source_jobs_postgres.py backend/tests/test_valuation_source_refresh.py backend/tests/test_daily_brief_schedule.py`. Exercise [the browser checks](../frontend/e2e/release.spec.ts) in the signed-in workflow harness.

Follow the [isolated drill](operations.md#record-a-local-switch). Check the saved model and a dated ledger after migration. Exercise worker loss, older images, a stopped test API and expired sign-in separately. Verify the browser clears current values and the export omits private fields. Never use an installed worker or a personal database as a fault injection target.

## Verify ranking and retrieval

In the backend test environment run `pytest -q backend/tests/test_relevance.py backend/tests/test_review_queue.py backend/tests/test_evidence_passages.py`. Run `python backend/scripts/compare_relevance.py` for 12 groups of 200 **Mock Data** trials. Compare unrestricted proposals against both baselines and `guarded_holdings` after protecting every holding. Event families must be disjoint across training and test. These are ranking diagnostics. The [later-day gate](roadmaps/delivery.md#later-day-ranking-protocol) uses independent genuine ratings.

On disposable PostgreSQL with the test dependencies run `python backend/scripts/evaluate_passage_retrieval.py --corpus data/reviews/retrieval-benchmark-v1.json --repeats 7` and `pytest -q backend/tests/integration/test_evidence_passages_postgres.py`. The `guarded` semantic arm is exploratory. The original gates still govern the unfiltered hybrid. Require independent, unseen questions before promotion. Check the December 10 corpus hash, 44 questions, no-answer misses and excluded records. The fresh scoped questions test exact citations, equivalent phrases, future material and absent evidence. Exercise rating, undo and phrase suggestions in `brief-focus.spec.ts` and `relevance-search.spec.ts`.
