# Sourced by this release's pinned local installer. All persistent state belongs to
# its private release directory. The helper never restores a dump or removes a volume.
maintenance_volume=market-intelligence-md-filescopy_marketintel_postgres_data

maintenance_db_mount() {
    inspect "$1" '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Type}} {{.Name}} {{.RW}}{{end}}{{end}}'
}

verify_postgres_selection() {
    local pg
    pg="$(container postgres)"
    identity postgres
    [[ "$(inspect "$pg" '{{.Image}} {{.State.Health.Status}}')" == "$1 healthy" &&
       "$(maintenance_db_mount "$pg")" == "volume $maintenance_volume true" ]] ||
        fail "PostgreSQL is outside the selected healthy image or original data volume."
    [[ "$(inspect "$pg" '{{range $p, $v := .HostConfig.PortBindings}}{{range $v}}{{printf "%s %s %s" $p .HostIp .HostPort}}{{end}}{{end}}')" == '5432/tcp 127.0.0.1 5432' ]] ||
        fail "The PostgreSQL binding has changed."
}

maintenance_record() {
    local file="$1" value="$2"
    printf '%s\n' "$value" > "$journal/$file.next"
    mv -f "$journal/$file.next" "$journal/$file"
}

maintenance_cluster() {
    sql "SELECT concat_ws('|', (pg_control_system()).system_identifier, current_setting('server_version_num'), current_setting('data_directory'), (SELECT string_agg(version_num, ',' ORDER BY version_num) FROM alembic_version), pg_is_in_recovery());"
}

maintenance_binary_hashes() {
    "$docker_bin" exec "$(container postgres)" sha256sum /usr/lib/postgresql/16/bin/postgres /usr/lib/postgresql/16/bin/pg_dump /usr/lib/postgresql/16/bin/pg_restore
}

maintenance_inventory() {
    "$docker_bin" exec -i -e PGOPTIONS='-c statement_timeout=120000' "$(container postgres)" \
        psql -X -w -qAt -v ON_ERROR_STOP=1 -U marketintel -d marketintel -f - \
        < "$base/scripts/recovery_inventory.sql" > "$1.next"
    [[ -s "$1.next" ]] || fail "No database content inventory was produced."
    mv -f "$1.next" "$1"
}

maintenance_backup_matches() {
    # The authorized operator runs this in a network-disabled container. The output
    # is only success/failure. The verifier validates checksums and the format-3 marker.
    local backup="$1"
    [[ -d "$backup" && ! -L "$backup" && -f "$backup/COMPLETE" ]] || return 1
    "$docker_bin" run --rm --pull never --network none --read-only --cap-drop ALL \
        --security-opt no-new-privileges:true --user "$(id -u):$(id -g)" \
        --mount "type=bind,src=$backup,dst=/backup,readonly" \
        --mount "type=bind,src=$base/scripts/recovery_metadata.py,dst=/checker/recovery_metadata.py,readonly" \
        --mount "type=bind,src=$journal/before.jsonl,dst=/before.jsonl,readonly" \
        --entrypoint python "$old_image" -c '
import json, pathlib, sys
sys.path.insert(0,"/checker")
import recovery_metadata as r
try:
    root = pathlib.Path("/backup")
    expected = json.loads(r.read_text(root / "content_inventory.json", 64 * 1024 * 1024))
    actual = r.normalize([json.loads(line) for line in pathlib.Path("/before.jsonl").read_text().splitlines() if line])
    r.compare(actual, expected)
    if r.validate(root)["format_version"] != 3:
        sys.exit(1)
except (OSError, ValueError, KeyError, TypeError, AssertionError):
    sys.exit(1)
'
}

maintenance_recovery_point() {
    local backup backup_root="$base/backups" path
    if [[ -f "$journal/backup" ]]; then
        backup="$(cat "$journal/backup")"
        [[ "${backup%/*}" == "$backup_root" ]] && maintenance_backup_matches "$backup" ||
            fail "The recorded pre-switch recovery set no longer validates."
        return
    fi
    for backup in "$backup_root"/*; do
        if maintenance_backup_matches "$backup"; then
            maintenance_record backup "$backup"
            return
        fi
    done
    COMPOSE_PROJECT_NAME="$project" COMPOSE_FILE="$base/docker-compose.yml:$active" \
        DOCKER_BIN="$docker_bin" BACKUP_ROOT="$backup_root" BACKUP_PRUNE=false \
        RECOVERY_PYTHON_IMAGE="$old_image" RECOVERY_POSTGRES_IMAGE="$from_db" \
        bash "$base/scripts/backup_local.sh" > "$journal/backup.log"
    path="$(sed -n 's/^BACKUP_DIR=//p' "$journal/backup.log")"
    [[ "${path%/*}" == "$backup_root" ]] && maintenance_backup_matches "$path" ||
        fail "The new recovery set does not match the quiesced database."
    maintenance_record backup "$path"
}

maintenance_app_pin() {
    if [[ "$1" == frontend ]]; then printf '%s\n' "$3"; else printf '%s\n' "$2"; fi
}

maintenance_wait_healthy() {
    local id="$1" status tick
    for ((tick=0; tick<150; tick++)); do
        status="$(inspect "$id" '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}')"
        case "$status" in
            'running healthy') return 0 ;;
            'running unhealthy'|'dead '*|'exited '*) fail "A selected service failed startup. The release journal was retained." ;;
        esac
        sleep 1
    done
    fail "A selected service did not become healthy within 150 seconds."
}

maintenance_start_id() {
    local id="$1" status
    status="$(inspect "$id" '{{.State.Status}}')"
    case "$status" in
        running) ;;
        created|exited) "$docker_bin" start "$id" >/dev/null ;;
        *) fail "Unexpected service status $status. No automatic restart." ;;
    esac
}

maintenance_stop_apps() {
    local role id pin status
    for role in frontend backend scheduler source_scheduler; do
        identity "$role"
        id="$(inspect "$(container "$role")" '{{.Id}}')"
        pin="$(maintenance_app_pin "$role" "$from_api" "$from_front")"
        [[ "$(inspect "$id" '{{.Image}}')" == "$pin" ]] || fail "Unexpected $role image before maintenance."
        status="$(inspect "$id" '{{.State.Status}}')"
        case "$status" in
            running) "$docker_bin" stop -t 60 "$id" >/dev/null ;;
            exited) ;;
            *) fail "Unexpected $role status during quiescence." ;;
        esac
    done
}

maintenance_resume_original() {
    # Recovery before the database switch only. Verify the complete original set
    # before starting even one role. A failure after the switch keeps writers off.
    local role name id pin
    [[ "$(hash_file "$active")" == "$from_hash" ]] || return 1
    verify_postgres_selection "$from_db"
    [[ "$(maintenance_cluster)" == "$(cat "$journal/cluster")" ]] || return 1
    maintenance_binary_hashes > "$journal/binaries.resume"
    cmp -s "$journal/binaries.before" "$journal/binaries.resume" || return 1
    for role in backend frontend scheduler source_scheduler; do
        identity "$role"
        name="$(container "$role")"; id="$(inspect "$name" '{{.Id}}')"
        pin="$(maintenance_app_pin "$role" "$from_api" "$from_front")"
        [[ -f "$journal/$role.original-id" && "$(cat "$journal/$role.original-id")" == "$id" &&
           "$(inspect "$id" '{{.Image}}')" == "$pin" ]] || return 1
        case "$(inspect "$id" '{{.State.Status}}')" in running|exited) ;; *) return 1 ;; esac
    done
    verify_loopback
    for role in backend frontend; do
        id="$(cat "$journal/$role.original-id")"
        maintenance_start_id "$id"; maintenance_wait_healthy "$id"
    done
    ready || return 1
    for role in scheduler source_scheduler; do maintenance_start_id "$(cat "$journal/$role.original-id")"; done
    verify_workers
}

maintenance_control_data() {
    # Check the offline cluster BEFORE an entrypoint can initialize a directory.
    local control stored_id
    [[ -z "$("$docker_bin" ps --no-trunc -q --filter "volume=$maintenance_volume")" ]] ||
        fail "Another running container already has the data volume mounted."
    control="$("$docker_bin" run --rm --pull never --network none --read-only --user postgres \
        --cap-drop ALL --security-opt no-new-privileges:true \
        --mount "type=volume,src=$maintenance_volume,dst=/var/lib/postgresql/data,readonly" \
        --entrypoint /usr/lib/postgresql/16/bin/pg_controldata "$expected_db" /var/lib/postgresql/data)"
    stored_id="$(printf '%s\n' "$control" | sed -n 's/^Database system identifier:[[:space:]]*//p')"
    [[ -n "$stored_id" && "$stored_id" == "${cluster_before%%|*}" ]] ||
        fail "Offline PostgreSQL cluster identity differs. Database startup was withheld."
    printf '%s\n' "$control" | grep -Eq '^Database cluster state:[[:space:]]*shut down[[:space:]]*$' ||
        fail "The data directory did not report a clean shutdown."
}

maintenance_assert_quiesced() {
    local role id pin
    for role in backend frontend scheduler source_scheduler; do
        identity "$role"
        id="$(inspect "$(container "$role")" '{{.Id}}')"
        pin="$(maintenance_app_pin "$role" "$from_api" "$from_front")"
        [[ "$(inspect "$id" '{{.Image}} {{.State.Status}}')" == "$pin exited" ]] ||
            fail "A writer or application role changed during database maintenance."
    done
}

maintenance_switch_db() {
    local pg id state temp active_hash current_image
    pg="$(container postgres)"
    active_hash="$(hash_file "$active")"
    [[ "$active_hash" == "$from_hash" || "$active_hash" == "$target_hash" ]] || fail "The selected release changed."
    # An interrupted Compose create can leave no container. A named external volume
    # must already exist; Docker must never create a replacement under this name.
    "$docker_bin" volume inspect --format '{{.Name}}' "$maintenance_volume" >/dev/null || fail "The original database volume is missing."
    if id="$("$docker_bin" container inspect -f '{{.Id}}' "$pg" 2>/dev/null)"; then
        identity postgres
        [[ "$(maintenance_db_mount "$id")" == "volume $maintenance_volume true" ]] || fail "The PostgreSQL mount changed."
        current_image="$(inspect "$id" '{{.Image}}')"
        state="$(inspect "$id" '{{.State.Status}}')"
        if [[ "$current_image" == "$expected_db" && "$state" == running && "$active_hash" == "$target_hash" ]]; then
            maintenance_wait_healthy "$id"; return
        fi
        [[ "$current_image" == "$from_db" || "$current_image" == "$expected_db" ]] || fail "Unrecognized database image."
        case "$state" in
            running) "$docker_bin" stop -t 90 "$id" >/dev/null ;;
            created|exited) ;;
            *) fail "Unexpected database state during the switch." ;;
        esac
    fi
    maintenance_control_data
    if [[ "$active_hash" != "$target_hash" ]]; then
        temp="$(mktemp "$active.XXXXXXXX")"
        cp "$target" "$temp"; chmod 600 "$temp"
        [[ "$(hash_file "$temp")" == "$target_hash" ]] || fail "Selector integrity check failed."
        mv -f "$temp" "$active"
    fi
    compose up --no-start --no-deps --no-build --pull never postgres
    identity postgres
    id="$(inspect "$pg" '{{.Id}}')"
    [[ "$(inspect "$id" '{{.Image}}')" == "$expected_db" && "$(maintenance_db_mount "$id")" == "volume $maintenance_volume true" ]] ||
        fail "Compose created an unexpected PostgreSQL service."
    verify_loopback
    maintenance_start_id "$id"
    maintenance_wait_healthy "$id"
}

maintenance_start_apps() {
    local role name id pin
    compose up --no-start --no-deps --no-build --pull never backend frontend scheduler source_scheduler
    for role in backend frontend scheduler source_scheduler; do
        identity "$role"
        name="$(container "$role")"; pin="$(maintenance_app_pin "$role" "$expected" "$expected_front")"
        [[ "$(inspect "$name" '{{.Image}} {{.HostConfig.RestartPolicy.Name}}')" == "$pin unless-stopped" ]] ||
            fail "$role was created with an unexpected image or restart policy."
    done
    verify_loopback
    for role in backend frontend; do
        id="$(inspect "$(container "$role")" '{{.Id}}')"
        maintenance_start_id "$id"; maintenance_wait_healthy "$id"
        [[ "$(inspect "$id" '{{.RestartCount}}')" == 0 ]] || fail "A selected application unexpectedly restarted."
    done
    ready || fail "Application readiness failed. Scheduled workers remain paused."
    for role in scheduler source_scheduler; do
        maintenance_start_id "$(inspect "$(container "$role")" '{{.Id}}')"
    done
    verify_workers
}

switch_maintenance() (
    set -euo pipefail
    umask 077
    local journal="$dir/maintenance-active" lock="$base/output/milestones/financial-automation-20261206/activation.lock"
    local phase from_hash from_api from_front from_db cluster_before pg role stamp worker_pid="" lock_held="" quiescing=false
    pg="$(container postgres)"
    [[ "$(hash_file "$base/scripts/backup_local.sh")" == 60e9378ccdbfdf40ccd092a6ad66c84f3ae68dc149f9472a85ea760e6dfac794 &&
       "$(hash_file "$base/scripts/recovery_common.sh")" == aa6d46a0614b701849ef19ca038c4118d4981ef2715ca431833c4fcfcd09a55d &&
       "$(hash_file "$base/scripts/recovery_inventory.sql")" == 243fdfb3c8ecfe8f6685ac487246213cb0067634265e2ef0a1786b26c33ec76a &&
       "$(hash_file "$base/scripts/recovery_metadata.py")" == e716e1c1e1f7c5fe6f800968ec15ad050b2a9ec7c8e0b5d7594d13b920c1d8d8 ]] ||
        fail "The reviewed recovery or fingerprint implementation changed."
    mkdir "$lock" || fail "Another local activation holds the maintenance lock."
    maintenance_release_worker_lock() {
        if [[ -n "$worker_pid" ]]; then
            exec 8>&-
            wait "$worker_pid" || true
            worker_pid=""
            exec 9<&-
        fi
    }
    maintenance_cleanup() {
        local status=$?
        trap - EXIT
        maintenance_release_worker_lock
        if [[ "$status" != 0 && "$quiescing" == true && -f "$journal/phase" && "$(cat "$journal/phase")" == quiesce ]]; then
            if ( set -e; maintenance_resume_original ); then
                echo "Pre-switch maintenance failed. The original services are running again." >&2
            else
                echo "Pre-switch maintenance stopped. Inspect the original services and retained journal before resuming." >&2
            fi
        fi
        if [[ -n "$lock_held" ]]; then rm -f "$lock_held/in" "$lock_held/out"; rmdir "$lock_held"; fi
        rmdir "$lock"
        exit "$status"
    }
    trap maintenance_cleanup EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    if [[ ! -d "$journal" ]]; then
        if [[ "$(hash_file "$active")" == "$target_hash" ]]; then
            verify_postgres_selection "$expected_db"
            for role in backend frontend scheduler source_scheduler; do
                identity "$role"
                [[ "$(inspect "$(container "$role")" '{{.Image}} {{.State.Running}}')" == "$(maintenance_app_pin "$role" "$expected" "$expected_front") true" ]] ||
                    fail "A selected application service needs inspection."
            done
            verify_loopback; ready; verify_workers
            echo "The requested release is already running."
            return
        fi
        [[ "$(hash_file "$active")" == "$selected" ]] || fail "Selection changed during preflight."
        quiet_window
        "$docker_bin" compose --project-directory "$base" -p "$project" -f "$base/docker-compose.yml" -f "$target" --profile automation config --quiet
        # Publish the complete initial journal atomically before stopping any role.
        local fresh
        fresh="$(mktemp -d "$dir/maintenance-preflight.XXXXXXXX")"
        printf '%s\n' "$selected" > "$fresh/from"
        printf '%s\n' "$target_hash" > "$fresh/to"
        printf '%s\n' 'quiesce' > "$fresh/phase"
        maintenance_cluster > "$fresh/cluster"
        maintenance_binary_hashes > "$fresh/binaries.before"
        for role in postgres backend frontend scheduler source_scheduler; do
            identity "$role"
            inspect "$(container "$role")" '{{.Id}}' > "$fresh/$role.original-id"
        done
        mv "$fresh" "$journal"
    fi
    [[ "$(cat "$journal/to")" == "$target_hash" ]] || fail "Finish or diagnose the existing maintenance direction before reversing it."
    from_hash="$(cat "$journal/from")"
    if [[ "$from_hash" == "$old_hash" && "$target_hash" == "$new_hash" ]]; then
        from_api="$old_image"; from_front="$old_front_image"; from_db="$old_db_image"
    elif [[ "$from_hash" == "$new_hash" && "$target_hash" == "$old_hash" ]]; then
        from_api="$new_image"; from_front="$front_image"; from_db="$new_db_image"
    else
        fail "Unexpected saved release direction."
    fi
    phase="$(cat "$journal/phase")"
    case "$phase" in quiesce|switch|validated) ;; *) fail "Unrecognized maintenance journal phase." ;; esac
    if [[ "$phase" == quiesce ]]; then
        verify_postgres_selection "$from_db"
        [[ "$(maintenance_cluster)" == "$(cat "$journal/cluster")" ]] || fail "The original cluster identity changed before maintenance."
        maintenance_binary_hashes > "$journal/binaries.current"
        cmp -s "$journal/binaries.before" "$journal/binaries.current" || fail "An original PostgreSQL binary changed before maintenance."
        [[ "$(hash_file "$active")" == "$from_hash" ]] || fail "Selector changed before quiescence."
        quiet_window
        lock_held="$(mktemp -d "${TMPDIR:-/tmp}/marketagent-pg-lock.XXXXXXXX")"
        mkfifo "$lock_held/in" "$lock_held/out"
        "$docker_bin" exec -i "$pg" psql -X -w -qAt -v ON_ERROR_STOP=1 -U marketintel -d marketintel <"$lock_held/in" >"$lock_held/out" &
        worker_pid=$!
        exec 8>"$lock_held/in" 9<"$lock_held/out"
        printf '%s\n' 'SELECT pg_try_advisory_lock(736218042);' >&8
        IFS= read -r -t 15 held <&9 && [[ "$held" == t ]] || fail "The financial worker lock is busy."
        quiet_window
        for role in backend frontend scheduler source_scheduler; do
            identity "$role"
            [[ "$(inspect "$(container "$role")" '{{.Id}}')" == "$(cat "$journal/$role.original-id")" ]] ||
                fail "An original service was replaced before quiescence."
        done
        quiescing=true
        maintenance_stop_apps
        kill -0 "$worker_pid" || fail "Lost worker exclusion before quiescence."
        maintenance_release_worker_lock
        [[ "$(sql "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND backend_type='client backend' AND pid<>pg_backend_pid();")" == 0 ]] ||
            fail "Another database client remains connected. Retry after it is idle."
        [[ "$(maintenance_cluster)" == "$(cat "$journal/cluster")" ]] || fail "Cluster identity changed while stopping the application."
        if [[ -f "$journal/before.jsonl" ]]; then
            mv "$journal/before.jsonl" "$journal/before-retry.$(date -u +%s).$$.jsonl"
        fi
        maintenance_inventory "$journal/before.jsonl"
        if [[ -f "$journal/backup" ]] && ! maintenance_backup_matches "$(cat "$journal/backup")"; then
            mv "$journal/backup" "$journal/backup-before-retry.$(date -u +%s).$$"
        fi
        maintenance_recovery_point
        maintenance_inventory "$journal/rechecked.jsonl"
        cmp -s "$journal/before.jsonl" "$journal/rechecked.jsonl" || fail "Data changed during the backup. Review the other writer."
        maintenance_record phase switch
        phase=switch
    fi
    cluster_before="$(cat "$journal/cluster")"
    [[ "$cluster_before" =~ ^[0-9]+\|16[0-9]+\|/var/lib/postgresql/data\|.+\|false$ || "$cluster_before" =~ ^[0-9]+\|16[0-9]+\|/var/lib/postgresql/data\|.+\|f$ ]] ||
        fail "Unexpected captured cluster, server, migration head or recovery state."
    if [[ "$phase" == switch ]]; then
        maintenance_assert_quiesced
        maintenance_recovery_point
        maintenance_switch_db
        verify_postgres_selection "$expected_db"
        [[ "$(maintenance_cluster)" == "$cluster_before" ]] || fail "Cluster, server version, migration head or data directory changed. Writers remain stopped."
        maintenance_binary_hashes > "$journal/binaries.after"
        cmp -s "$journal/binaries.before" "$journal/binaries.after" || fail "A PostgreSQL server or recovery tool binary changed. Writers remain stopped."
        maintenance_inventory "$journal/after.jsonl"
        cmp -s "$journal/before.jsonl" "$journal/after.jsonl" || fail "Table or PDF contents differ. Writers remain stopped."
        maintenance_record phase validated
    fi
    verify_postgres_selection "$expected_db"
    [[ "$(maintenance_cluster)" == "$cluster_before" ]] || fail "Selected database changed after verification."
    maintenance_start_apps
    # Bind the frozen proof to the actual containers that passed readiness.
    # Publish the completed directory only after every evidence file is hashed.
    for role in postgres backend frontend scheduler source_scheduler; do
        inspect "$(container "$role")" '{{.Id}}' > "$journal/$role.selected-id"
        inspect "$(container "$role")" '{{.Image}}' > "$journal/$role.selected-image"
    done
    local entry digest
    (
        cd "$journal"
        for entry in from to cluster phase binaries.before binaries.after before.jsonl rechecked.jsonl after.jsonl *.original-id *.selected-id *.selected-image; do
            digest="$(hash_file "$entry")"
            printf '%s  %s\n' "$digest" "$entry"
        done
    ) > "$journal/verified.sha256.next"
    mv "$journal/verified.sha256.next" "$journal/verified.sha256"
    stamp="$(date -u +%Y%m%dT%H%M%SZ)"
    mv "$journal" "$dir/maintenance-complete-$stamp-$$"
    echo "Verified the original cluster, recovery set, all table and PDF contents, application readiness and both workers."
)
