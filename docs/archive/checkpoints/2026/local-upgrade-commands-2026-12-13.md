# Superseded local upgrades, December 6–13, 2026

> Historical commands for specific predecessor images only. Do not execute these as an update sequence. Use the [installed stack guide](../../../operations.md#select-the-installed-local-stack) to identify the project, image IDs, workers and recovery point. The old packages may no longer exist.

## Activate the December 13 research improvements

Use this local package only on the personal installation running `08bcb6e`. Leave the app idle. The first command inspects readiness and image IDs. The second records the tested branch locally and switches the app and workers. It uses the existing database and checks the contents of 17 groups of records before and after the switch. It does not change the schedule. Run the first command again for the active version.

~~~bash
bash output/research-improvements-20261213/install.command --check
bash output/research-improvements-20261213/activate.command
~~~

If interrupted, rerun the activation command. To return to the previous images, run `bash output/research-improvements-20261213/install.command --rollback`. This leaves the source branch and saved records in place. Keep both image pairs until verification is complete.

## Apply the December 10 search and portfolio update

The personal installation runs the December 10 search and portfolio update. Run the release helper with `--check` to check the qualified images, service identities and readiness. On an installation using the qualified predecessor, `--apply` activates the frontend and backend using the private Compose settings in the project Terminal. [Release helper](../../../../docker/releases/passage-search-20261210/activate.command) · [Installed verification](../../../../data/reviews/passage-search-installed-20261210.json)

~~~bash
bash docker/releases/passage-search-20261210/activate.command --check
bash docker/releases/passage-search-20261210/activate.command --apply
~~~

The helper supports `--rollback` to restore the qualified predecessor. The [handoff](../../../HANDOFF.md#next-work) records the current installation.


## Install the research expansion

The December 7 expansion is installed. Its guarded installer upgrades the personal database from `x6x6x6x6x6x6` to `ad04jobcount`. From the project Terminal, run the command below after the candidate, populated restore and current installation pass preflight. It uses the local Compose settings, checks the original cluster and volume, and quiesces the frontend, backend and both workers. It compares every original table and stored PDF inside the migration transaction before starting the new app. `--check` inspects without switching. If interrupted, rerun the same `--apply` command so the journal can resume from the database’s actual state. [Installer](../../../../docker/releases/research-expansion-20261207/activate.command) · [Candidate verification](../../../../docker/releases/research-expansion-20261207/README.md)

~~~bash
bash docker/releases/research-expansion-20261207/activate.command --apply
~~~

## Install the financial revision update

The December 7 backend update adds dated revision pairs to manual and scheduled FRED Processing Runs. It retains up to 100 pairs per child and reports the total and any truncation. Each pair identifies the incoming and retained value, the observation date, and whether the earlier value came from stored history or from the same response. The API exposes the evidence through the existing Processing Runs endpoint. The read-only checker below can diagnose earlier runs.

The update is installed on the personal stack. For an installation still on its qualified predecessor, run the guarded update once from the project Terminal. It reuses the normal Compose configuration and replaces the backend and its two workers. The frontend, PostgreSQL and existing database volume stay in service. The guard checks the selected images, worker schedule, database, service identity and application readiness. Use `--check` for preflight and `--check-rollback` to inspect the recovery pins. [Installed proof](../../../../data/reviews/financial-revision-installed-20261207.json) · [Qualified image and verification](../../../../data/reviews/financial-revision-release-20261207.json) · [Guarded installer](../../../../docker/releases/financial-revision-20261207/activate.command)

~~~bash
bash docker/releases/financial-revision-20261207/activate.command --apply
~~~

## Install the NFCI review update

The personal installation runs this release. To switch a matching installation from its qualified predecessor, run the guarded command from the project Terminal. It updates the backend, frontend and both workers against the existing database. Use `--check` to inspect the release and `--rollback` to restore the preceding image selection. [Installed verification](../../../../data/reviews/nfci-review-installed-20261210.json) · [Installer](../../../../docker/releases/nfci-review-20261210/activate.command)

~~~bash
bash docker/releases/nfci-review-20261210/activate.command --apply
~~~

After activation, Data Health shows the original collection outcome and the number of reviewed and pending revisions. The December 9–10 NFCI runs each show 92 reviewed and zero pending. A later conflicting value stays in the review queue. [Evidence by observation](../../../../data/reviews/nfci-observation-review-20261210.json)

## December 6 valuation release

The installed combined financials and valuation release includes exact SEC document hashes, annual guidance ranges and saved conditional valuations. From the repository root in the private project Terminal, use the first command for a read-only preflight and the second to activate the verified images. The helper verifies the current installation, both rollback images, source manifests, owner, the four issuers and the next 15 minutes of scheduled work. It holds the worker lock while updating the API, frontend and both workers. The same database container and volume stay in use. To return to the preceding source-lineage release, run this helper with `--rollback`. [Combined release and installation record](../../../../data/reviews/valuation-release-20261206.json) · [Preceding financial release](../../../../data/reviews/financial-source-preflight-20261206.json)

~~~bash
bash output/milestones/valuation-scenarios-20261206/activate.command --check
bash output/milestones/valuation-scenarios-20261206/activate.command --apply
~~~

After activation, verify the backend, frontend and both worker image IDs against the combined release record and check both readiness endpoints. Confirm that the PostgreSQL container ID still matches its preflight value. Run the packaged four-company exercise below and compare the four returned issuer records with `results` in the dated receipt. It uses the public filing bundle and a separate in-memory database. Monday's scheduled Processing Run has its own verification below. [Expected issuer results](../../../../data/reviews/issuer-valuation-scenarios-20261206.json)

~~~bash
docker exec market_intel_backend python -B backend/scripts/verify_issuer_scenario_valuations.py
~~~

## December 6 example portfolio

For the December 6 portfolio candidate, run the guarded installer from the project root in the local Terminal. Its preflight checks the selected images, original database, worker schedules and readiness. The release receipt distinguishes the staged candidate from the running installation. [Portfolio release](../../../../data/reviews/portfolio-release-20261206.json)

~~~bash
bash output/milestones/portfolio-reconciliation-20261206/activate.command --check
bash output/milestones/portfolio-reconciliation-20261206/activate.command --apply
~~~

On December 6, Compose recreated all four application containers and the backend became healthy. The frontend and two workers remained in Created state after the installation lock was released. Starting those three existing containers restored the UI and both workers. For a recurrence, verify the release image, Compose project/service identity and loopback bindings before starting any stopped role. Recheck the frontend, backend, worker processes and original database afterward. [Installed recovery record](../../../../data/reviews/portfolio-release-20261206.json)

## December 7 integrated release

The December 7 release updates the backend, frontend, two workers and the operating-system packages in PostgreSQL. The installed portfolio release supplies the fallback. From the project root, rebuild a missing operator package from its matching reviewed source revision. The existing staged package can run its checks directly after later source changes. The second command checks the staging files, both sets of installed image pins, local endpoints, original database volume and worker schedule. [Release and rollback identities](../../../../data/reviews/integrated-contrast-release-20261207.json)

~~~bash
node docker/releases/integrated-local/stage.mjs
bash output/milestones/integrated-local-contrast-20261207/activate.command --check
~~~

The candidate passed its browser and preservation checks. To activate the verified images, run the following command in the local project Terminal.

~~~bash
bash output/milestones/integrated-local-contrast-20261207/activate.command --apply
~~~

The guard pauses the application and workers, checks or creates a verified current recovery set and compares the original cluster, PostgreSQL binaries, tables and stored PDF contents before resuming writes. The completed maintenance journal preserves this comparison after new prices, research and job receipts arrive. An interrupted switch keeps a local maintenance journal. Follow the guard’s diagnostic and retry the same direction after resolving the cause. After the switch, the continuation runs the postcheck below. It verifies the installed images, current readiness, saved maintenance comparison and original cluster, then writes a receipt for the switch. The same guard accepts `--rollback` to reselect the preceding release. [Maintenance and recovery checks](../../../../data/reviews/backend-integration-20261206.json)

~~~bash
node output/milestones/integrated-local-contrast-20261207/check-preservation.mjs --verify
~~~

If a managed session requires its configured transport to reach the published localhost ports, run `node docker/releases/integrated-local/verify-managed-loopback.mjs`. It compares each published readiness result with a direct read inside the installed container and uses the same locked preservation verifier. [Installed proof](../../../../data/reviews/integrated-installed-preservation-20261207T072013Z-57757.json) · [Verifier release](../../../../data/reviews/integrated-postcheck-release-20261207.json)
