# Operations

This guide owns commands that inspect or change an existing installation, ingest
external data, or manage recovery. Run from the repository root. First-time setup
lives in [Local development](local-development.md); tests and builds live in
the [runbook](execution-runbook.md). Inspect each command's side effects before
running it. Dated machine-specific observations are not fresh runtime checks.

## Select the installed local stack

The personal installation uses Compose project `market-intelligence-review-20261112-financial-history`. Its local override selects the reviewed images, network and original database volume. From the repository root, define this command once in the terminal used for the examples on this page. On another installation, use its verified project and override. [First-time setup](local-development.md#first-time-configuration)

~~~bash
installed_compose() {
  docker compose -p market-intelligence-review-20261112-financial-history -f docker-compose.yml \
    -f output/milestones/product-development-20261107/runtime-images.yml "$@"
}
installed_compose --profile '*' ps --all
~~~

Use [normal runtime commands](#general-runtime-commands) to start the installed services.

The Daily Brief and valuation source workers both run under the `automation` profile on this installation. Include `--profile automation` when checking their service definitions. pgAdmin is optional. The optional pgAdmin image has a
registry-qualified digest so Docker can fetch that exact version when needed.
Backend/frontend health checks use 30-second steady-state intervals and
five-second startup intervals. An unhealthy transition can therefore take longer
to report than the former ten-second polling; endpoints remain available for
an immediate explicit check. Startup/schema validation is unchanged.
Backup/restore helpers select a project through COMPOSE_PROJECT_NAME and accept
an ordered COMPOSE_FILE list, separated by COMPOSE_PATH_SEPARATOR (default `:`).
Each path becomes a separate `-f` argument, including paths with spaces. The local
November 15 repair validates every file and resolved configuration, then compares
the ordered absolute paths with the running database's Compose configuration label
before a dump or restore. Missing/mismatched configuration fails closed.
For this installation the list must include the base file followed by the runtime
override above. Verify images, volumes and writers without printing resolved secrets.
The backup helper restores a new dump into a temporary database and checks its contents before marking it complete. The November 21 recovery set captures `w5w5w5w5w5w5`. The December 7 expansion recovery set captures the personal database at `x6x6x6x6x6x6`. Its isolated upgrade to `ad04jobcount` preserved 110 original business tables and one stored PDF. The expansion installer rechecks that inventory before changing the database. For a future upgrade, compare the current live inventory again because quotes and processing records can change after startup. All retained recovery sets postdate the four guarded historical migrations. Off-device recovery requires its own rehearsal. [Expansion installer](#install-the-research-expansion) · [Retained versions and upgrade verification](../data/reviews/populated-legacy-upgrade-20261210.json) · [When to make a backup](#when-to-make-a-backup)

Ordinary updates should reuse this selected Compose project. Apply the
[change-triggered backup policy](#when-to-make-a-backup), reusing a compatible
verified recovery set for application-only changes. Record the prior override,
image IDs and mounts; preserve private settings without printing their values.
Preserve source reports, review receipts and backup files from a container's
writable layer before removing it. Keep the installed, verified images as the
recovery baseline; retain a preceding version only while an update is being
verified. A chain of stopped application stacks is not the backup strategy.
Stop old writers and PostgreSQL before any replacement shares the same volume.
Verify one selected container per service and backup-helper database selection.

For a PostgreSQL operating-system update, compare the server, dump and restore
binary hashes across the two images. Verify the same PostgreSQL version,
cluster system identifier, data-directory mount and migration head after the
switch. A replacement container gets a new ID. The cluster and original volume
must match. Take the pre-switch table and original-asset fingerprints with
writers quiesced, compare them before resuming writes, then open the saved
portfolio and research records through the app. A mismatch requires diagnosis
before enabling the workers. Use the [backup policy](#when-to-make-a-backup)
to select a recovery point covering the latest saved work.

If an exceptional investigation must retain an old container, renaming it does
not change its Compose labels. Isolate that retained project from the replacement
until the investigation is complete. The November 12
[checkpoint](archive/checkpoints/2026/handoff-review-2026-11-12.md) and
output/milestones/financial-completion-20261112/deployment-history retain the
earlier rollout evidence; they do not require indefinite container retention.

## Apply the December 10 search and portfolio update

The personal installation runs the December 10 search and portfolio update. Run the release helper with `--check` to check the qualified images, service identities and readiness. On an installation using the qualified predecessor, `--apply` activates the frontend and backend using the private Compose settings in the project Terminal. [Release helper](../docker/releases/passage-search-20261210/activate.command) · [Installed verification](../data/reviews/passage-search-installed-20261210.json)

~~~bash
bash docker/releases/passage-search-20261210/activate.command --check
bash docker/releases/passage-search-20261210/activate.command --apply
~~~

The helper supports `--rollback` to restore the qualified predecessor. The [handoff](HANDOFF.md#next-work) records the current installation.

## Update only the frontend

Use this for a presentation-only release after source application, frontend
tests/typecheck and documentation checks. The [Geist UI notes](geist-ui.md)
describe visual acceptance. For the combined Geist and adapter release, use the [frontend and backend checklist](roadmaps/ui-adapter-worklist.md#release-checklist). First verify the selected
project, current frontend image ID, mounts and port bindings using the existing
base file and runtime override. Preserve unrelated working-tree edits and all
private settings. A source patch alone does not change a production container.

Define the installed-stack command above, then choose an unused release tag from the repository root.

~~~bash
frontend_image="market-intelligence-review-frontend:$(date -u +%Y%m%dT%H%M%SZ)"
installed_compose --profile '*' ps --all
installed_compose images frontend
docker build --tag "$frontend_image" frontend
~~~

Stop if the build fails. Record the previous frontend image reference and ID;
then set only `services.frontend.image` in the existing runtime override to the
new image reference. Keep the same two Compose files, project name, network,
volumes and other service images. Adding a third persistent override changes the
configuration-file labels checked by the existing recovery helpers.

After source/build gates pass and the override is reviewed, replace only the
frontend. This command does not recreate PostgreSQL, the backend or workers:

~~~bash
installed_compose config --quiet && \
  installed_compose up -d --no-deps --no-build frontend
installed_compose --profile '*' ps --all
curl --fail http://127.0.0.1:3000/api/auth/readiness
curl --fail http://127.0.0.1:8000/api/readiness
~~~

Wait for frontend readiness before browser acceptance; startup can take time.
Verify sign-in, affected routes, both themes and mobile layout against existing
records. Record the actual source revision, image ID and scoped results in
[Current State](current-state.md). Do not mark the UI installed merely because
the build succeeded. If it fails acceptance, restore the prior frontend image
reference in the same override and repeat the frontend-only replacement.
Keep that predecessor until verification passes, then apply the
[retention policy](#essential-retention-policy). This change needs no database
dump, migration, seed, restore, new normal stack or volume removal.

## Rotate the local database password

This is an operator maintenance step, not an instruction for an agent to read
protected settings. It changes the existing role password without dropping data.
Finish active application writes first, retain a fresh verified backup, and keep
the old password privately until authentication is verified. Do not paste either
password into chat or commands. Never use `docker compose down -v`.

1. Privately add POSTGRES_PASSWORD to the root `.env`: at least 32 random URL-safe
   characters (letters, digits, `_`, `-`). Preserve all other settings. Update any
   separately configured host DATABASE_URL privately. Leave pgAdmin disabled and
   PGADMIN_DEFAULT_PASSWORD unset unless that separate service is required.
2. Use the current [installed-stack selection](#select-the-installed-local-stack). Record which services are running and validate their configuration. The stop command covers both installed workers. If pgAdmin is running, stop it under its own profile before rotating the credential.

   ~~~bash
   installed_compose --profile '*' ps --status running --services
   installed_compose --profile automation config --quiet
   installed_compose --profile automation stop frontend backend scheduler source_scheduler
   docker exec -it market_intel_postgres psql -X -U marketintel -d marketintel
   ~~~

3. At the database prompt, enter `\password marketintel`, then enter the new
   password twice at the hidden prompts. Use `\q` to exit. This changes the role;
   the PostgreSQL container's startup variable alone cannot do that for an existing volume.
4. Recreate the previously running services with their current images and matching private setting. For the five-service installation verified December 6, use the following commands.

   ~~~bash
   installed_compose --profile automation up -d --no-build --force-recreate postgres backend frontend scheduler source_scheduler
   installed_compose --profile '*' ps --all
   ~~~

5. Verify backend/frontend/database health, sign-in and the user-selected company
   list. Preserve the November 9 research scope; do not automatically reseed or restore removed companies.
   Test password authentication with `docker exec -it market_intel_postgres psql
   -h 127.0.0.1 -U marketintel -d marketintel -W`, then `SELECT 1;` and `\q`.
   Restore the optional services only if they were running before rotation. Record status only, never
   credential values. If clients fail, keep them stopped and correct the matching
   private setting; the same local database prompt can reset the role without a
   restore or data loss. Recheck all table/asset fingerprints afterward.

The November 2 rotation is already verified. These steps are for a future rotation,
which is complete only after private input and authentication/data checks pass.
Check the current override and actual service identities for each future rotation. The [installed verification](current-state.md#dated-validation) records the last observed deployment.

## Normal runtime operations

### Valuation source refresh

The installed combined financials and valuation release includes exact SEC document hashes, annual guidance ranges and saved conditional valuations. From the repository root in the private project Terminal, use the first command for a read-only preflight and the second to activate the verified images. The helper verifies the current installation, both rollback images, source manifests, owner, the four issuers and the next 15 minutes of scheduled work. It holds the worker lock while updating the API, frontend and both workers. The same database container and volume stay in use. To return to the preceding source-lineage release, run this helper with `--rollback`. [Combined release and installation record](../data/reviews/valuation-release-20261206.json) · [Preceding financial release](../data/reviews/financial-source-preflight-20261206.json)

~~~bash
bash output/milestones/valuation-scenarios-20261206/activate.command --check
bash output/milestones/valuation-scenarios-20261206/activate.command --apply
~~~

After activation, verify the backend, frontend and both worker image IDs against the combined release record and check both readiness endpoints. Confirm that the PostgreSQL container ID still matches its preflight value. Run the packaged four-company exercise below and compare the four returned issuer records with `results` in the dated receipt. It uses the public filing bundle and a separate in-memory database. Monday's scheduled Processing Run has its own verification below. [Expected issuer results](../data/reviews/issuer-valuation-scenarios-20261206.json)

~~~bash
docker exec market_intel_backend python -B backend/scripts/verify_issuer_scenario_valuations.py
~~~

For another installation, select a build containing the worker, set `VALUATION_REFRESH_ENABLED=true` and `VALUATION_REFRESH_OWNER_ID` to an existing local user ID in the private configuration, then start the services below. The schedule is weekdays at 07:00 America/New_York, including daylight-saving changes. It covers active companies with exchange and local-symbol identities.

~~~bash
installed_compose --profile automation up --no-build -d backend source_scheduler
installed_compose --profile automation ps
installed_compose --profile automation logs --tail=50 source_scheduler
~~~

Manual refresh: open a company's valuation draft and choose **Fetch latest source
inputs**. It saves current edits, queues the job and polls progress. The worker
checks every 30 seconds. **Refresh Stored Inputs** performs no provider fetch.
Both paths preserve explicit edits and require review before model creation.
Source refreshes do not approve financial candidates or recalculate saved models.

The December 6 changes add an **SEC annual filings** step before **SEC annual facts**. The receipt records filings found, newly stored accessions, duplicates and previously missing texts recovered. A repeat may legitimately add zero filings. When a step fails, inspect its Processing Run and retry from the draft. The December 6 installation showed both workers running. Run 298 supplied the first weekday result on December 7. Data Health retains the four issuer outcomes, source links and duplicate counts.

Expand **Potential outlook passages** in the annual filings step for matched sentences, filing dates and original links. The worker checks up to 4 MiB per filing, returns at most four passages per filing and 16 per company, and reports truncation. The range display recognizes explicit annual tax-rate and capex ranges. Inspect the filing date, units, original conditions and any interim revisions before using a range in a forecast. [Numerical range verification](../data/reviews/annual-guidance-ranges-20261206.json) · [Original-filing verification](../data/reviews/annual-outlook-verification-20261206.json)

#### Queued source lookups

The full-build source worker also serves queued OpenFIGI lookups once the durable-jobs migration and worker code are installed. In Research Lab, **Queued OpenFIGI lookups** shows when the worker last checked in, the job's processing run, attempts, and saved response. A worker can repeat the public read if it stops before saving the response. After that checkpoint, its successor uses the stored bytes. Jobs have separate three-attempt limits for fetching and finishing. The worker reports a stale check-in after 90 seconds. [Job API](adapters/README.md#market-identity-and-calendar)

#### Install the research expansion

The December 7 expansion is installed. Its guarded installer upgrades the personal database from `x6x6x6x6x6x6` to `ad04jobcount`. From the project Terminal, run the command below after the candidate, populated restore and current installation pass preflight. It uses the local Compose settings, checks the original cluster and volume, and quiesces the frontend, backend and both workers. It compares every original table and stored PDF inside the migration transaction before starting the new app. `--check` inspects without switching. If interrupted, rerun the same `--apply` command so the journal can resume from the database’s actual state. [Installer](../docker/releases/research-expansion-20261207/activate.command) · [Candidate verification](../docker/releases/research-expansion-20261207/README.md)

~~~bash
bash docker/releases/research-expansion-20261207/activate.command --apply
~~~

#### Install the financial revision update

The December 7 backend update adds dated revision pairs to manual and scheduled FRED Processing Runs. It retains up to 100 pairs per child and reports the total and any truncation. Each pair identifies the incoming and retained value, the observation date, and whether the earlier value came from stored history or from the same response. The API exposes the evidence through the existing Processing Runs endpoint. The read-only checker below can diagnose earlier runs.

The update is installed on the personal stack. For an installation still on its qualified predecessor, run the guarded update once from the project Terminal. It reuses the normal Compose configuration and replaces the backend and its two workers. The frontend, PostgreSQL and existing database volume stay in service. The guard checks the selected images, worker schedule, database, service identity and application readiness. Use `--check` for preflight and `--check-rollback` to inspect the recovery pins. [Installed proof](../data/reviews/financial-revision-installed-20261207.json) · [Qualified image and verification](../data/reviews/financial-revision-release-20261207.json) · [Guarded installer](../docker/releases/financial-revision-20261207/activate.command)

~~~bash
bash docker/releases/financial-revision-20261207/activate.command --apply
~~~

#### Install the NFCI review update

The personal installation runs this release. To switch a matching installation from its qualified predecessor, run the guarded command from the project Terminal. It updates the backend, frontend and both workers against the existing database. Use `--check` to inspect the release and `--rollback` to restore the preceding image selection. [Installed verification](../data/reviews/nfci-review-installed-20261210.json) · [Installer](../docker/releases/nfci-review-20261210/activate.command)

~~~bash
bash docker/releases/nfci-review-20261210/activate.command --apply
~~~

After activation, Data Health shows the original collection outcome and the number of reviewed and pending revisions. The December 9–10 NFCI runs each show 92 reviewed and zero pending. A later conflicting value stays in the review queue. [Evidence by observation](../data/reviews/nfci-observation-review-20261210.json)

#### Verify an unattended financial run

The app’s source worker is configured for 07:00 New York on weekdays and needs the Mac and Docker to be running. The user removed both Codex schedules on December 8. To check a run manually, follow its original receipt to completion, diagnose failures and record any retry separately. Reproduce the example portfolio on the latest trading day with four supported closing prices. A morning receipt can contain the previous session’s close. Check for an existing capture before saving a newly supported date. [Scheduling decision](roadmaps/review-decisions.md#current-scope)

The installed release includes the revision-aware checker. Substitute the desired New York date for subsequent read-only checks.

~~~bash
docker exec -e 'PGOPTIONS=-c default_transaction_read_only=on' market_intel_backend \
  python -B backend/scripts/check_financial_refresh_acceptance.py \
  --date 2026-12-07 --ticker AAPL --ticker NVDA --ticker META --ticker GOOGL
~~~

A check before the due time or during collection returns exit 2. Exit 0 means all expected source, draft and price outcomes verified. Exit 1 covers incomplete evidence, a provider failure, a nonscheduled date or a historical revision requiring review. A pure FRED revision hold returns `review_required` with the series, child ID and count. Compare the official vintages, preserve the earlier values and link the resulting evidence to the child. Monday’s reconciliation accounted for all 89 held differences. Exit 3 means the checker could not inspect the database or configuration. Inspect the linked child runs for each issuer and the two shared FRED series. A repeat may find only previously stored observations. A manual retry has its own receipt and retains the original scheduled outcome. Keep both IDs. [Official vintage comparison](../data/reviews/nfci-vintage-reconciliation-20261207.json)

If Docker is offline, record the time and the checker’s inability to start. The scheduled result stays unknown until its database receipts can be inspected. At the next available check, run the command for each unresolved date before checking the current cycle. A same-day worker startup can still create that day’s due run. Keep the original monitoring observation and append a dated follow-up. [December 7 unavailable observation](../data/reviews/financial-refresh-observation-20261207.json) · [Later verified scheduled result](../data/reviews/financial-refresh-followup-20261207.json)

For a FRED vintage review, compare each distinct stored/incoming pair with the official release available at each cutoff. A difference from the stored row may already have existed in the preceding release. In Research Lab, open **Source and document adapters** and select **FRED vintage observations** to capture the series, cutoff and observation window. Enter the returned document ID with the same request to replay it offline. Record the source document, processing runs and per-date findings in the review receipt. The original ingestion statuses describe what happened during collection. [Completed NFCI review](../data/reviews/nfci-observation-review-20261210.json)

The report also shows whether SEC originals, CompanyFacts and owned drafts verified for each issuer. For CompanyFacts, `run_pinned_snapshot` means the checker matched the document ID, issuer and full original payload hash recorded by the child, including duplicate-only runs. Older receipts may show `legacy_issuer_evidence`, which only establishes that supporting issuer evidence existed by the time the run finished. A price or FRED problem retains its own outcome. For price results, check the market date, retrieval time, and available daily history. An Alpha Vantage trading date can precede retrieval by several days. Earlier quote records that only retained retrieval time cannot establish an original trading date.

To check duplicate handling before a scheduled run, replay the retained public SEC responses from the repository root. The checker reads the installed database and runs the importer twice per issuer in temporary in-memory databases. It reports source hashes, selected periods and duplicate counts. The scheduled worker supplies the separate live provider and draft outcomes. [December 6 comparison](../data/reviews/financial-source-preflight-20261206.json)

~~~bash
docker exec -i market_intel_backend python - --as-of 2026-12-04 --ticker AAPL --ticker NVDA --ticker META --ticker GOOGL < backend/scripts/replay_financial_companyfacts.py
~~~

The optional `--as-of` switch selects the latest verified SEC original retrieved, ingested and stored before the following midnight in New York. The checker verifies the selected filing and period dates and writes only to a temporary scratch database. Omit the switch for a replay of the latest retained sources.

For Friday’s four-company check, the December 4 cutoff applies to the retained filing and market records available in the installation at that time. Prices retrieved later can support a separately dated retrospective portfolio calculation. [Friday source inventory and replay](../data/reviews/financial-weekend-replay-20261206.json)

To reproduce the example, use the [four closing-price rows from the original import](../data/reviews/example-portfolio-closes-20261204.csv). The USD amounts, market timestamps and source URLs match the price references in installed snapshot 25. From the repository root, `sha256sum -c data/reviews/local-research-inputs-20261206.sha256` verifies the original CSV and eight retained records spanning financials, valuations, portfolio reconciliation and the linked research decision. Preserve this dated set when the next run adds evidence. [Input checksums](../data/reviews/local-research-inputs-20261206.sha256)

To prepare local extraction labels from existing reviewed decisions, run the following in the selected installation once the updated backend is present. The export uses verified native SEC observations, groups related filings, and reports unreviewed or unverifiable records separately. Store the output locally. [Command and effects](../backend/scripts/README.md)

~~~bash
installed_compose exec -T backend python backend/scripts/export_financial_review_labels.py --ticker AAPL --ticker NVDA --ticker META --ticker GOOGL > /tmp/marketagent-sec-review-labels.json
~~~

The worker must stay running for manual queued jobs even if weekday automation
is disabled. A weekday startup after 07:00 runs that day's single due job; it does
not backfill older dates. A stopped/interrupted job is marked failed on the next
worker cycle and requires explicit retry. Provider failures and manual India
coverage appear in Data Health, not as fake success. Existing brief scheduling
remains separate.

### Activate and verify the example portfolio

For the December 6 portfolio candidate, run the guarded installer from the project root in the local Terminal. Its preflight checks the selected images, original database, worker schedules and readiness. The release receipt distinguishes the staged candidate from the running installation. [Portfolio release](../data/reviews/portfolio-release-20261206.json)

~~~bash
bash output/milestones/portfolio-reconciliation-20261206/activate.command --check
bash output/milestones/portfolio-reconciliation-20261206/activate.command --apply
~~~

On December 6, Compose recreated all four application containers and the backend became healthy. The frontend and two workers remained in Created state after the installation lock was released. Starting those three existing containers restored the UI and both workers. For a recurrence, verify the release image, Compose project/service identity and loopback bindings before starting any stopped role. Recheck the frontend, backend, worker processes and original database afterward. [Installed recovery record](../data/reviews/portfolio-release-20261206.json)

To check the USD example after a capture, run the installed verifier with the portfolio owner’s ID. It checks ledger cash, quantities, prices, dated captures and calculated outputs, including the intermediate snapshots used for time-weighted returns.

~~~bash
docker exec -e 'PGOPTIONS=-c default_transaction_read_only=on' market_intel_backend \
  python -B backend/scripts/check_example_portfolio_reconciliation.py \
  --portfolio-id 2 --user-id YOUR_LOCAL_OWNER_ID --market-date 2026-12-07 --as-of-date 2026-12-10
~~~

### Verify the integrated local release

The December 7 release updates the backend, frontend, two workers and the operating-system packages in PostgreSQL. The installed portfolio release supplies the fallback. From the project root, rebuild a missing operator package from its matching reviewed source revision. The existing staged package can run its checks directly after later source changes. The second command checks the staging files, both sets of installed image pins, local endpoints, original database volume and worker schedule. [Release and rollback identities](../data/reviews/integrated-contrast-release-20261207.json)

~~~bash
node docker/releases/integrated-local/stage.mjs
bash output/milestones/integrated-local-contrast-20261207/activate.command --check
~~~

The candidate passed its browser and preservation checks. To activate the verified images, run the following command in the local project Terminal.

~~~bash
bash output/milestones/integrated-local-contrast-20261207/activate.command --apply
~~~

The guard pauses the application and workers, checks or creates a verified current recovery set and compares the original cluster, PostgreSQL binaries, tables and stored PDF contents before resuming writes. The completed maintenance journal preserves this comparison after new prices, research and job receipts arrive. An interrupted switch keeps a local maintenance journal. Follow the guard’s diagnostic and retry the same direction after resolving the cause. After the switch, the continuation runs the postcheck below. It verifies the installed images, current readiness, saved maintenance comparison and original cluster, then writes a receipt for the switch. The same guard accepts `--rollback` to reselect the preceding release. [Maintenance and recovery checks](../data/reviews/backend-integration-20261206.json)

~~~bash
node output/milestones/integrated-local-contrast-20261207/check-preservation.mjs --verify
~~~

If a managed session requires its configured transport to reach the published localhost ports, run `node docker/releases/integrated-local/verify-managed-loopback.mjs`. It compares each published readiness result with a direct read inside the installed container and uses the same locked preservation verifier. [Installed proof](../data/reviews/integrated-installed-preservation-20261207T072013Z-57757.json) · [Verifier release](../data/reviews/integrated-postcheck-release-20261207.json)

### General runtime commands

These commands change the normal local runtime; use only within the requested
workflow. A code review or diagnosis alone does not authorize deploying changes.

~~~bash
installed_compose --profile automation up --no-build -d postgres backend frontend scheduler source_scheduler
installed_compose --profile '*' ps
installed_compose logs --tail=100 backend frontend
curl --fail http://localhost:8000/api/health
curl --fail http://localhost:8000/api/readiness
~~~

Readiness checks DB/schema/migrations; liveness only proves a responding process.
If readiness fails, inspect returned blockers before changing the database.

~~~bash
installed_compose exec backend alembic heads
installed_compose exec backend alembic current
installed_compose exec backend alembic upgrade head
~~~

Upgrade only an intact compatible migration chain. Never stamp/drop/reset data
to hide a missing revision. Never chmod a Docker socket to 666; inspect Desktop,
context and permissions instead.

Optional deterministic worker:

~~~bash
installed_compose --profile automation up --no-build -d scheduler
installed_compose --profile automation logs --tail=100 scheduler
installed_compose --profile automation stop scheduler
~~~

Scheduled briefs do not call external AI. Explicit AI refresh remains user-driven.
pgAdmin is optional via the admin profile. Normal Compose ports now specify
127.0.0.1. Existing containers need recreation to apply this, not just restart.
Do not recreate PostgreSQL without checking the persistent volume and backup;
never remove a database volume to change its port binding.

### Resource inspection and bounded cleanup

Measure after startup and again while idle. CPU can exceed 100% when a process
uses more than one core. Docker's memory limit is a ceiling, not memory consumed;
Desktop's VM can use additional memory outside these container measurements.

~~~bash
docker stats --no-stream
docker system df
installed_compose --profile '*' ps --all
~~~

For occasional database administration, start pgAdmin explicitly and stop it
when finished. It has no automatic restart policy in the current configuration:

~~~bash
installed_compose --profile admin up -d pgadmin
installed_compose --profile admin stop pgadmin
~~~

Apply the [essential retention policy](#essential-retention-policy) after measuring
the selected Docker context and filesystem. Reproducible cache is temporary working
material, not a recovery copy. Clear identified unused build/test material once its
operation has finished; avoid broad system/volume pruning. Shared layers mean Docker
categories are not an exact sum of extra host disk use. Record actual before/after
measurements, not only the displayed reclaimable estimate.

An unattached volume or stopped container can still contain unique data. Inspect
its mounts, role and content classification before removal. Existing authority to
remove disposable material does not authorise destroying unknown unique records.
No automatic pruning is configured by these instructions.

The [installed verification](current-state.md#dated-validation) records the last observed services. Docker can share image layers across tags. Inspect the current context before removing a container, image or volume.

The December 6 cleanup reduced image storage from 12.6 GB to 7.66 GB. During the next build, the December 7 cleanup reclaimed a further 2,186,969,069 image bytes across three measured removals. New builds between measurements brought the final image store to 7.49 GB. The installed services, database volumes, release and recovery images passed their checks. [December 6 and 7 cleanup](../data/reviews/docker-storage-cleanup-20261206.json) · [November 12 cleanup](../data/reviews/docker-storage-cleanup-20261112.json)

### Essential retention policy

Updated November 18, 2026: the user requires at most one retained backup set.
This replaces the earlier seven-local/four-weekly-copy target and blanket retention
of stopped rollback stacks. It is an operating policy, not installed automated
pruning. Retain the following roles, not a fresh copy per task or build.

| Material | Retention rule | Release condition |
|---|---|---|
| Live database and original asset stores | Keep the active authoritative data and required assets | Never delete/reset as routine cleanup |
| Original source reports, reviewed evidence, saved model versions and decision receipts | Keep canonical originals and the references needed to interpret decisions | Remove only proved redundant physical copies; unique evidence/history is not build waste |
| Current recovery set | One latest verified complete set covering database and required assets, with manifest and checksums | Replace only after the successor passes the required verification; never remove the only good copy first |
| Pre-change recovery role | Use the single verified set as the pre-change recovery point | Replace it after the change and successor restore proof pass; no separately retained predecessor |
| Current runtime images | Keep images used by the installed services | Retire a replaced image after the new service passes its scoped checks and no active rollback role needs it |
| Application rollback image | At most one predecessor per changed service while validating that deployment | Release after readiness, affected browser behavior and compatibility checks pass; no permanent stopped rollback container |
| Tools/test image | Keep only a currently required, non-redundant image | Retire when a verified replacement exists or the workflow no longer needs it |
| Containers, networks and volumes from completed tests | Remove exact identified disposable resources after evidence is captured | Confirm they have no active task, live mount or unique data; do not infer this from their name alone |
| Build cache and intermediate images | Temporary during active iteration; target zero unneeded cache at rest | Remove after the associated build/verification completes; do not interrupt another active job |
| Screenshots, reports and logs | Keep a compact validation receipt, representative proof and the minimum evidence needed for unresolved failures | Remove repeated captures, bulk exports and reproducible logs once they add no unique diagnostic value |
| Failed/incomplete backup or restore artifacts | Keep failure reason and the minimum necessary reproducer; retain any unique recoverable data | After diagnosis, remove disposable payloads by exact path; failure must never displace the verified recovery set |

The local recovery budget is one verified set at rest. Creating and verifying its
replacement temporarily requires both copies; remove the predecessor immediately
after the successor passes. A failed replacement must preserve the previous copy.
This favours current recovery over a long series of historical restore dates;
source revisions and model/decision history remain in the application.
Do not rotate an active pre-change set merely because a newer timestamp exists.

An older archive containing unique historical records is not proved redundant by
the existence of a current dump. Classify it explicitly: required recovery, unique
retained evidence, or disposable duplicate. Record the reason and the next review
condition for any exception. Do not create an archive of material already classified
as disposable merely to feel safer deleting it; that does not reclaim space.

#### When to make a backup

| Change | Required treatment |
|---|---|
| Documentation, read-only investigation, screenshots, ordinary frontend/layout change | No new database dump. Reuse existing recovery material |
| Application-only deployment with no schema/data mutation | Reuse a compatible verified recovery set; temporarily retain the changed service's current image |
| Schema migration, database-engine change or substantial persisted-data rewrite/import | Verify a suitable pre-change recovery set and matching asset/compatibility basis before writes |
| Meaningful research/data changes accumulated since the last verified recovery point | Refresh the current set at the end of that meaningful write session, then retire the superseded set under this policy |
| Unchanged data or repeated testing of the same source revision | No duplicate backup or copied evidence bundle |

The format-3 helper verifies a dump by restoring it in isolation. Inspecting a checksum alone establishes file integrity. A historical-schema upgrade, off-device key recovery and a current-format restore each need their own evidence. Record which was exercised. Keep new test records out of the normal installation. [Deferred rehearsals](limitations.md#ordered-operator-handoff)

#### Cleanup procedure and receipt

1. Inventory exact paths/resource IDs, sizes, live references and task ownership.
   Do not read or export secret settings as part of inventory.
2. Identify the active database/assets, current verified recovery set, any active
   pre-change pin, current images and unique source/evidence dependencies.
3. Compare proposed duplicates by bytes/hash and logical contents where needed.
   A filename, age, stopped state, untracked status or Docker reclaimable label is
   insufficient. Keep referenced evidence at its canonical location.
4. Remove only the identified disposable targets within the user's cleanup scope.
   Unknown unique-data deletion needs a specific disposition, not a broad prune.
5. Confirm retained recovery checksums, runtime readiness and required mounts. For
   persisted-data operations, compare the affected records and preservation basis;
   do not create a full database dump just to prove a CSS or documentation edit.
6. Record one compact receipt: task/date, exact removed IDs/paths, retained roles,
   verification and measured byte savings. Reuse it in other docs by link.

Do not add a scheduled job or notification to enforce this policy without a user
request for automation. The backup script defaults to pruning off and retains one
verified set when pruning is explicitly enabled. Enable it only after confirming
the current change no longer needs the predecessor. It validates script-owned
folders; unrelated archives require a separate inventory and exact-path cleanup.

## Data and operational tools

The [adapter operator guide](adapters/README.md) covers explicit Research Lab/source
actions, provider keys, optional image build arguments, isolated OCR and reference
snapshot refresh. These source additions do not install themselves into a running
stack. Keep the existing Compose project, data and review state when scheduling a
rollout; verify its exact image/profile identity. Marker currently reports a
dependency conflict, and Docling needs preprovisioned models plus an inference check.

### US benchmark intake

The user-approved US-specific January 2026 sources have separate dated filenames.
This explicit, audited import does not fetch new versions or approve mappings:

~~~bash
installed_compose exec -T backend python scripts/ingest_damodaran.py --market US
~~~

It supports beta_methods, wacc_methods, margin, capex, roe and working_capital.
Use `--only` to select these contracts. Repeating the same bytes is idempotent;
changed dates/populations require a separately registered source version. The
default `--market IN` retains the existing India workflow. Inspect coverage in
Data Health, then use **Refresh Stored Inputs** on an existing draft. New priors
remain review-required and do not alter saved models.

### Scoped Indian benchmark intake

For a selected Indian contract, define the [installed-stack command](#select-the-installed-local-stack) and use `--market IN --only`. This example writes capex and ROE records from the local versioned sources. Choose the contracts for the actual review. [Supported source groups](data-sources.md)

~~~bash
installed_compose exec -T backend python scripts/ingest_damodaran.py --market IN --only capex roe
~~~

### Other tools

- The old `scripts/evaluate_financial_extraction.py` command is unavailable and
  exits nonzero. It never compared actual extraction with independent answers;
  its historical percentage output is not validation evidence. Use **Evaluation
  Lab** at `/evaluations` with a complete, separately reviewed reference and the
  exact stored text hash. This evaluates local text only, not PDF/XBRL parsing,
  financial approval or AI interpretation. The compatibility notice and its
  regression run in repository/release checks; older built images can retain
  the retired script until rebuilt.
- backend/scripts/check_ai_provider.py is an explicit external Gemini check, not
  a deterministic test. It sends only the fixed prompt `Reply exactly OK.`, uses
  GEMINI_API_KEY/GEMINI_MODEL from the backend environment and persists a sanitized
  Processing Run with model, prompt version and input hash. No company, portfolio
  or research records are sent. After a deliberate local configuration change:

  ~~~bash
  installed_compose up -d --no-deps backend
  installed_compose exec -T backend python backend/scripts/check_ai_provider.py
  ~~~

  Rebuild the backend first if source changed. An optional `--model` probes an
  override without changing configuration; health only uses runs for the current
  configured model. Success proves connectivity, not AI output quality or quota.
- scripts/ingest_damodaran.py imports supported source contracts and writes data.
  Inspect its --only options; generic inventory is not typed application support.
- scripts/verify_milestone_a.py is retired and exits unavailable, including with
  legacy --write flags. Use authenticated Data Health for provider checks and the
  release baseline runner for isolated software verification.
- backend/scripts/check_portfolio_real_input_readiness.py is a read-only,
  owner-scoped preflight. It does not seed, refresh, capture snapshots or satisfy
  the manual browser gate.
- scripts/backup_local.sh and restore_local.sh own backup/restore. Inspect exact
  targets and get data-loss authorization before restore/reset/volume deletion.
  Alembic checks older revisions before applying any changes. PostgreSQL holds table locks through the upgrade transaction.
  The guard protects populated tables at `2167b87f7054`, non-null pricing multiples at `8550649236ca`,
  and private rows about to receive a fallback owner at `a1a1a1a1a1a1` or `b8b8b8b8b8b8`.
  The runner refuses offline SQL generation across these revisions. Use the online migration so it can inspect the data and hold the database lock through the upgrade.
  Empty predecessors can upgrade. Populated predecessors that trigger a guard retain their records and revision.
  Resolve the legacy definition or rightful owner before a preserving conversion. A current-head database skips earlier revisions.
  On an explicitly selected installation, `python -m app.db.migration_safety` prints just the table names and counts of fallback-owned records.
  An empty object means no matching rows in the supported private tables. This read-only diagnostic does not assign an owner.
  [PostgreSQL preservation evidence](archive/checkpoints/2026/integration-review-2026-11-19.md)
  Format 3 verifies the completed dump in a network-disabled, bounded scratch
  PostgreSQL 16 container; normal writes can continue. Its manifest contains all
  public table counts/content fingerprints and both PDF stores' byte hashes.
  Scratch readiness requires a successful TCP query to its `proof` database,
  with bounded connection/retry waits; socket readiness during initialization
  alone does not authorize restore. Startup failure retains an incomplete folder.
  Paths, complete checksums, format and inventory are checked before replacement.
  A format-3 backup becomes complete only when its atomic `COMPLETE` file matches
  the manifest hash. Payload/checksum files are flushed before publishing that
  marker; finalization does not rename the containing directory. This works with
  the observed macOS managed-workspace directory-rename restriction. No broad
  filesystem permission change is needed. This is not a power-loss guarantee.
  Restore rejects missing, changed or linked markers before touching the database.
  Existing verified format-2 folders remain readable. Restore refuses `.partial`
  or linked folders; format 1 needs explicit
  `RESTORE_ALLOW_LEGACY=true` and provides only count-based verification.
  It stops running/restarting `scheduler` and `source_scheduler` writers before database
  replacement and resumes only those that were running after verification.
  Custom worker names use `DAILY_BRIEF_SERVICE` and `SOURCE_REFRESH_SERVICE`;
  set them to empty for a stack without those workers. Quiesce any other writers
  manually. Worker lifecycle regressions use fake Docker, not the normal database.
  When a new verified recovery point is required, use an authorised separate
  environment and compare every table plus original asset bytes. A frontend-only
  update does not trigger a new dump or restore rehearsal. Within an explicitly
  authorised drill scope, run `bash scripts/drill_backup_restore.sh` for the concurrent-write
  and original-byte drill. It builds `docker-compose.recovery.yml`, publishes no
  ports, checks the actual tmpfs data directory and never adopts an existing project.
  Fake-Docker and metadata tests cover corruption, failures, interruptions and
  worker state. PostgreSQL 16 is the supported fingerprint basis.
  `BACKUP_ROOT` selects a local folder. Directories/files use 0700/0600. Failed
  backups retain a folder without a valid `COMPLETE` marker for inspection. Old
  `.partial` backups remain incomplete. Script retention defaults off; its current
  fallback count is one if pruning is explicitly enabled. The count-only helper
  deletes older verified format-2/3 folders owned by the script and preserves
  invalid, unrelated, legacy and linked folders. It does not protect active pins.
  Apply the [essential retention policy](#essential-retention-policy), keep automatic
  pruning off during an active rollback need, and never remove the only verified recovery copy.
  The metadata helper uses host Python when available; set
  `RECOVERY_PYTHON_IMAGE=market-intelligence-tools:local` after building the tools
  target to use bounded, network-disabled Docker instead. `DOCKER_BIN` accepts
  the Docker executable path; `COMPOSE_ENV_FILE=/dev/null` is mandatory for agent
  drills. Operator restores must supply the same reviewed Compose environment
  as the normal app, without printing or sharing its values.
  Off-device procedure: choose an encrypted removable/off-device destination,
  copy one complete verified folder, keep recovery keys/environment separately,
  then restore the retrieved copy into the disposable environment and compare
  every table/PDF hash. A same-disk folder or cloud sync alone is not that proof.
  No transfer, credential rotation, pruning or scheduled job is performed by default.
- Root legacy scripts are not maintained entry points unless explicitly verified.

### Backup maintenance cadence

Use the change-triggered [essential retention policy](#essential-retention-policy).
No backup is required for every working day, review, UI edit or application rebuild.
A meaningful data-write session or a relevant migration creates a recovery need;
an unchanged database does not. Avoid duplicate before/intermediate/after dumps
when one existing verified set and one necessary successor cover the operation.

Off-device protection remains deferred in the current release scope. If the user
later supplies an encrypted destination, define its bounded retention and retrieval
test at that time. Do not silently start weekly copying or preserve four weekly
copies under the superseded guidance. Same-disk recovery does not protect against
loss of the device.

This is an operating procedure, not a configured schedule. No recurring task,
transfer, secret export, encryption-key storage or deletion is authorized merely
by this paragraph. Use a separate explicit scheduling request for automation.
The [acceptance prerequisites](limitations.md#acceptance-prerequisites)
records the missing destination and privately retained recovery method; same-disk
folders cannot complete M03-07.
