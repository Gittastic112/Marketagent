#!/bin/bash
# Backend and worker update for newly observed FRED revisions. --check and --check-rollback are read-only.
set -euo pipefail
umask 077
dir="$(cd "$(dirname "$0")" && pwd -P)"
base="$(cd "$dir/../../.." && pwd -P)"
active="$base/output/milestones/product-development-20261107/runtime-images.yml"
previous="$dir/runtime-images.previous.yml"
candidate="$dir/runtime-images.candidate.yml"
project=market-intelligence-review-20261112-financial-history
base_compose_hash=f7665625fa4a82011d1858ef472742c35d5091f815ba25016b4375c714edf4e7
old_hash=87a91ba659d53fb5a7e87ea6a5170eea2cd256e350db499a76810b146f243e61
new_hash=981eaa678fd7fc2e78dc481a96c9e74374b37745deda90f7dc1db51604c105b4
new_tag=market-intelligence-review-backend:20261207-financial-revision-628716405d8a
new_image=sha256:16c87fd6d06e8131a47fbf113f0bfac45e392f04115d414206e477ac122f9121
old_tag=market-intelligence-review-backend:20261206-integrated-repaired-445fd98e9977
old_image=sha256:89fc7b734f4daf03dccc42b89fa6a8f86ed6e07b1cdea1fa99c2cde7b77296ee
front_image=sha256:a0e33a948c21421e37a3d817be7555a566361f32556e034ecd3fe37ae976d319
db_image=sha256:028d536400ffde7e02b5468d670b8e7a861fccdbda7e68293e008e007476a4e4
mode="${1:---check}"
docker_bin="$(command -v docker || true)"
[[ -n "$docker_bin" ]] || docker_bin=/Applications/Docker.app/Contents/Resources/bin/docker
fail() { echo "$1" >&2; exit 1; }
hash_file() { /usr/bin/openssl dgst -sha256 -r "$1" | cut -d ' ' -f 1; }
inspect() { "$docker_bin" container inspect -f "$2" "$1"; }
container() { echo "market_intel_$1"; }
compose() {
    "$docker_bin" compose --project-directory "$base" -p "$project" -f "$base/docker-compose.yml" -f "$active" --profile automation "$@"
}
sql() {
    "$docker_bin" exec -e PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=10000' market_intel_postgres \
        psql -X -w -qAt -v ON_ERROR_STOP=1 -U marketintel -d marketintel -c "$1"
}
identity() {
    local name role
    role="$1"
    name="$(container "$role")"
    [[ "$(inspect "$name" '{{index .Config.Labels "com.docker.compose.project"}}')" == "$project" &&
       "$(inspect "$name" '{{index .Config.Labels "com.docker.compose.service"}}')" == "$role" ]] ||
        fail "Unexpected Compose ownership for $name."
}
ready() {
    curl -q -fsS --max-time 10 -o /dev/null http://127.0.0.1:8000/api/readiness &&
    curl -q -fsS --max-time 10 -o /dev/null http://127.0.0.1:3000/api/auth/readiness
}
quiet_window() {
    local reason
    reason="$(sql "WITH clock AS (
      SELECT CURRENT_TIMESTAMP AT TIME ZONE 'America/New_York' AS local_now
    ), financial_schedule AS (
      SELECT local_now, local_now::date + n AS due_day FROM clock CROSS JOIN generate_series(0,1) AS n
    ) SELECT CASE
      WHEN EXISTS (SELECT 1 FROM processing_runs WHERE status IN ('queued','running')
        AND run_type IN ('valuation_source_refresh','daily_brief_schedule')) THEN 'financial or Daily Brief work is queued or running'
      WHEN EXISTS (SELECT 1 FROM daily_brief_schedules WHERE enabled AND
        (lease_expires_at > CURRENT_TIMESTAMP OR next_run_at <= CURRENT_TIMESTAMP + INTERVAL '15 minutes'))
        THEN 'a Daily Brief lease or schedule is active or due within 15 minutes'
      WHEN EXISTS (SELECT 1 FROM financial_schedule WHERE EXTRACT(ISODOW FROM due_day) BETWEEN 1 AND 5
        AND due_day + TIME '07:00' <= local_now + INTERVAL '15 minutes'
        AND NOT EXISTS (SELECT 1 FROM processing_runs WHERE run_type='valuation_source_refresh'
          AND metadata_json->>'user_id'='local-user' AND metadata_json->>'scheduled_for'=due_day::text))
        THEN 'a financial batch is due or starts within 15 minutes'
      ELSE 'idle' END")"
    [[ "$reason" == "idle" ]] || fail "Wait for a quiet rollout window: $reason."
}
case "$mode" in --check|--check-rollback|--apply|--rollback) ;; *) fail "Use --check, --check-rollback, --apply or --rollback." ;; esac
[[ $# -le 1 ]] || fail "Supply at most one mode."
[[ "$(hash_file "$base/docker-compose.yml")" == "$base_compose_hash" ]] || fail "The base Compose definition changed."
[[ "$(hash_file "$previous")" == "$old_hash" && "$(hash_file "$candidate")" == "$new_hash" ]] ||
    fail "A staged selector does not match its release fingerprint."
[[ "$(hash_file "$dir/sources.json")" == "d7764a10fa3c1c59bdb894dfdb83321d23ca0b1a550923f8611e1902febf6718" ]] || fail "Release input manifest differs."
selected="$(hash_file "$active")"
[[ "$selected" == "$old_hash" || "$selected" == "$new_hash" ]] || fail "The active selection has changed."
[[ "$("$docker_bin" image inspect -f '{{.Id}}' "$old_tag")" == "$old_image" &&
   "$("$docker_bin" image inspect -f '{{.Id}}' "$new_tag")" == "$new_image" ]] || fail "A pinned image changed."
identity postgres
identity frontend
for name in market_intel_backend market_intel_frontend; do
    address="$(inspect "$name" '{{range .HostConfig.PortBindings}}{{range .}}{{.HostIp}}:{{.HostPort}} {{end}}{{end}}')"
    case "$name" in
        market_intel_backend) expected_address='127.0.0.1:8000 ' ;;
        market_intel_frontend) expected_address='127.0.0.1:3000 ' ;;
    esac
    [[ "$address" == "$expected_address" ]] || fail "Unexpected loopback binding for $name."
done
[[ "$(inspect market_intel_postgres '{{.Image}} {{.State.Health.Status}}')" == "$db_image healthy" &&
   "$(inspect market_intel_frontend '{{.Image}} {{.State.Health.Status}}')" == "$front_image healthy" ]] ||
    fail "The database or frontend identity or health changed."
[[ "$(inspect market_intel_postgres '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Name}}{{end}}{{end}}')" == market-intelligence-md-filescopy_marketintel_postgres_data ]] ||
    fail "Unexpected database volume."
db_container="$(inspect market_intel_postgres '{{.Id}}')"
front_container="$(inspect market_intel_frontend '{{.Id}}')"
[[ "$(sql 'SELECT version_num FROM alembic_version')" == x6x6x6x6x6x6 ]] || fail "The database schema has changed."
[[ "$(sql "SELECT count(*) FROM users WHERE id='local-user'")" == 1 ]] || fail "The configured local owner is missing."
[[ "$(sql "SELECT string_agg(ticker, ',' ORDER BY ticker) FROM companies WHERE active AND primary_exchange IS NOT NULL AND local_symbol IS NOT NULL")" == AAPL,GOOGL,META,NVDA ]] ||
    fail "The eligible financial universe changed."
for role in backend scheduler source_scheduler; do
    name="$(container "$role")"
    if ! "$docker_bin" container inspect -f '{{.Id}}' "$name" >/dev/null 2>&1; then
        [[ "$mode" == --rollback ]] || fail "$role is missing."
        continue
    fi
    identity "$role"
    running_image="$(inspect "$name" '{{.Image}}')"
    [[ "$running_image" == "$old_image" || "$running_image" == "$new_image" ]] || fail "$role uses an unknown image."
    if [[ "$mode" != --rollback ]]; then
        expected="$old_image"
        [[ "$selected" != "$new_hash" ]] || expected="$new_image"
        [[ "$running_image" == "$expected" && "$(inspect "$name" '{{.State.Running}} {{.HostConfig.RestartPolicy.Name}}')" == "true unless-stopped" ]] ||
            fail "The selected and running $role disagree. Inspect the installation or use --rollback."
    fi
done
quiet_window
if [[ "$mode" != --rollback ]]; then ready || fail "Application readiness failed."; fi
if [[ "$mode" == --check-rollback ]]; then echo "Read-only rollback preflight passed. The original backend and both worker images can be reselected in the verified quiet window."; exit 0; fi
if [[ "$mode" == --check ]]; then echo "Preflight passed. Release images, current selectors, application readiness, database, owner, four issuers and the 15-minute idle window verified."; exit 0; fi

# Share the previous installer's mutex. Also hold the worker's PostgreSQL lock
# across the restart, closing the race between checking its queue and stopping it.
if [[ "$mode" == --apply && "$selected" == "$new_hash" ]]; then
    echo "Qualified backend and workers already selected."
    exit 0
fi
lock="$base/output/milestones/financial-automation-20261206/activation.lock"
mkdir "$lock" || fail "Another activation is in progress."
scratch=""
guard_pid=""
lock_stream_ready=false
cleanup() {
    trap '' PIPE
    if [[ -n "$guard_pid" ]]; then
        if [[ "$lock_stream_ready" == true ]]; then
            # End this psql session explicitly so its advisory lock is released even on a failed acquisition.
            printf '%s\n' '\q' >&8 || true
            exec 8>&- 9<&-
        else
            kill "$guard_pid" 2>/dev/null || true
        fi
        wait "$guard_pid" 2>/dev/null || true
    fi
    if [[ -n "$scratch" ]]; then
        rm -f "$scratch/in" "$scratch/out"
        rmdir "$scratch" || true
    fi
    rmdir "$lock" || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP
scratch="$(mktemp -d "${TMPDIR:-/tmp}/marketagent-financial-lock.XXXXXXXX")"
mkfifo "$scratch/in" "$scratch/out"
"$docker_bin" exec -i -e PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=10000' market_intel_postgres \
    psql -X -w -qAt -v ON_ERROR_STOP=1 -U marketintel -d marketintel <"$scratch/in" >"$scratch/out" &
guard_pid=$!
exec 8>"$scratch/in" 9<"$scratch/out"
lock_stream_ready=true
printf '%s\n' 'SELECT pg_try_advisory_lock(736218042);' >&8
IFS= read -r -t 15 held <&9 && [[ "$held" == t ]] || fail "Financial worker connection or lock is busy. No selection changed."
quiet_window
[[ "$(hash_file "$active")" == "$selected" ]] || fail "Selection changed during preflight."
target="$candidate"; expected="$new_image"; target_hash="$new_hash"
if [[ "$mode" == --rollback ]]; then target="$previous"; expected="$old_image"; target_hash="$old_hash"; fi
# Validate with the staged selector before atomically selecting it. Only the
# operator's own Compose invocation resolves its private configuration.
"$docker_bin" compose --project-directory "$base" -p "$project" -f "$base/docker-compose.yml" -f "$target" --profile automation config --quiet
quiet_window
kill -0 "$guard_pid" || fail "Lost financial worker exclusion before activation."
if [[ "$selected" != "$target_hash" ]]; then
    temp="$(mktemp "$active.XXXXXXXX")"
    cp "$target" "$temp"; chmod 600 "$temp"
    [[ "$(hash_file "$temp")" == "$target_hash" ]] || fail "Selection copy failed integrity check."
    mv -f "$temp" "$active"
fi
compose up -d --no-deps --pull never --no-build --wait --wait-timeout 150 backend scheduler source_scheduler ||
    fail "Application recreation failed. Inspect local services and use --rollback to recover the previous release."
for role in backend scheduler source_scheduler; do
    name="$(container "$role")"
    identity "$role"
    [[ "$(inspect "$name" '{{.Image}} {{.State.Running}} {{.HostConfig.RestartPolicy.Name}}')" == "$expected true unless-stopped" ]] ||
        fail "$role did not start on the selected image with its restart policy."
done
for role in scheduler source_scheduler; do
    name="$(container "$role")"
    module=app.workers.daily_brief_scheduler
    [[ "$role" != source_scheduler ]] || module=app.workers.valuation_source_scheduler
    "$docker_bin" exec "$name" python -c '
import pathlib, sys
def is_worker(path, module):
    try:
        fields = path.read_bytes().split(b"\0")
    except (FileNotFoundError, PermissionError, ProcessLookupError):
        return False
    return len(fields) >= 3 and fields[0].split(b"/")[-1] in {b"python", b"python3"} and fields[1:3] == [b"-m", module]
sys.exit(0 if any(is_worker(p, sys.argv[1].encode()) for p in pathlib.Path("/proc").glob("[0-9]*/cmdline")) else 1)
' "$module" || fail "$role does not have its expected worker process."
    [[ "$(inspect "$name" '{{.RestartCount}}')" == 0 ]] || fail "$role restarted unexpectedly. Inspect the local worker."
done
[[ "$(inspect market_intel_postgres '{{.Id}}')" == "$db_container" &&
   "$(inspect market_intel_frontend '{{.Id}}')" == "$front_container" &&
   "$(inspect market_intel_backend '{{.State.Health.Status}}')" == healthy ]] || fail "Runtime preservation or health check failed."
ready || fail "Application endpoints are not ready."
for name in market_intel_backend market_intel_frontend; do
    actual="$(inspect "$name" '{{range .HostConfig.PortBindings}}{{range .}}{{.HostIp}}:{{.HostPort}} {{end}}{{end}}')";
    [[ "$name:$actual" == "market_intel_backend:127.0.0.1:8000 " || "$name:$actual" == "market_intel_frontend:127.0.0.1:3000 " ]] || fail "Loopback binding changed for $name."
done
echo "Verified selected backend and both worker images, restart policies, readiness, and unchanged database and frontend container IDs."
