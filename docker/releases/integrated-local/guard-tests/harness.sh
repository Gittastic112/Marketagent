#!/bin/bash
set -euo pipefail
sandbox=$1
mode=$2
base=$sandbox/base
dir=$sandbox/release
mock_storage=$sandbox/state
new_hash=new-selector
old_hash=old-selector
expected=new-api
expected_front=new-web
expected_db=new-postgres
new_image=new-api
front_image=new-web
new_db_image=new-postgres
old_image=old-api
old_front_image=old-web
old_db_image=old-postgres
project=fixture
active=$base/active
target=$base/new
target_hash=new-selector
docker_bin=mock_docker
export MOCK_STORAGE=$mock_storage
mkdir -p "$sandbox/tmp"
export TMPDIR=$sandbox/tmp
. "$(dirname "$0")/../postgres-maintenance.sh"
if [[ $mode == init ]]; then
    mkdir -p "$base/output/milestones/financial-automation-20261206" "$dir" "$mock_storage" "$base/scripts" "$base/backups"
    echo old-selector > "$active"
    echo new-selector > "$target"
    echo "101|160009|/var/lib/postgresql/data|mock_head|false" > "$mock_storage/cluster"
    echo "101" > "$mock_storage/control-id"
    echo "shut down" > "$mock_storage/control-state"
    echo "$maintenance_volume" > "$mock_storage/mount"
    echo mock-data-A > "$mock_storage/inventory"
    echo mock-binary-A > "$mock_storage/binaries"
    : > "$base/scripts/recovery_inventory.sql"
    cat > "$base/scripts/backup_local.sh" <<'SH'
#!/bin/bash
set -eu
echo backup-invoked >> "$MOCK_STORAGE/events"
if [[ -f "$MOCK_STORAGE/change-during-backup" ]]; then
    case "$(cat "$MOCK_STORAGE/change-during-backup")" in
        cluster) echo "202|160009|/var/lib/postgresql/data|mock_head|false" > "$MOCK_STORAGE/cluster" ;;
        binaries) echo changed > "$MOCK_STORAGE/binaries" ;;
        role) touch "$MOCK_STORAGE/backend-replaced" ;;
    esac
fi
if [[ -e "$MOCK_STORAGE/backup-fail" ]]; then echo "Mock Data backup failure" >&2; exit 31; fi
mkdir -p "$BACKUP_ROOT/mock-backup"
echo mock > "$BACKUP_ROOT/mock-backup/COMPLETE"
cp "$MOCK_STORAGE/inventory" "$BACKUP_ROOT/mock-backup/inventory"
echo "BACKUP_DIR=$BACKUP_ROOT/mock-backup"
SH
    for role in frontend backend scheduler source_scheduler postgres; do
        echo running > "$mock_storage/$role-status"
        case "$role" in frontend) pin=old-web ;; postgres) pin=old-postgres ;; *) pin=old-api ;; esac
        echo "$pin" > "$mock_storage/$role-image"
    done
    exit
fi
selected=$(cat "$active")
fail() { echo "STOP: $*" >&2; exit 41; }
container() { printf 'mock_%s\n' "$1"; }
identity() { case "$1" in postgres|backend|frontend|scheduler|source_scheduler) : ;; *) fail "unknown mock role";; esac; }
hash_file() {
    case "$1" in
        "$base/scripts/"*) openssl dgst -sha256 "$PWD/scripts/${1##*/}" | awk '{print $NF}' ;;
        */*) cat "$1" ;;
        *) openssl dgst -sha256 -r "$1" | cut -d ' ' -f 1 ;;
    esac
}
sql() { case "$1" in *pg_stat_activity*) echo 0;; *pg_control_system*) cat "$mock_storage/cluster";; *) fail "unknown mock SQL";; esac; }
quiet_window() { :; }
ready() { :; }
verify_workers() { :; }
verify_loopback() { :; }
inspect() {
    local role=${1#mock_} format=$2 image status
    image=$(cat "$mock_storage/$role-image")
    status=$(cat "$mock_storage/$role-status")
    case "$format" in
        *'.Mounts'*) echo "volume $(cat "$mock_storage/mount") true" ;;
        *PortBindings*) echo '5432/tcp 127.0.0.1 5432' ;;
        '{{.Image}} {{.State.Health.Status}}') echo "$image healthy" ;;
        '{{.Image}} {{.HostConfig.RestartPolicy.Name}}') echo "$image unless-stopped" ;;
        '{{.Image}} {{.State.Running}}') [[ "$status" == running ]] && echo "$image true" || echo "$image false" ;;
        '{{.Image}} {{.State.Status}}') echo "$image $status" ;;
        '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}') echo "$status healthy" ;;
        '{{.State.Status}}') echo "$status" ;;
        '{{.Id}}') if [[ $role == backend && -e "$mock_storage/backend-replaced" ]]; then echo mock_replacement; else echo "mock_$role"; fi ;;
        '{{.Image}}') echo "$image" ;;
        '{{.RestartCount}}') echo 0 ;;
        *) fail "Unmocked inspect format: $format" ;;
    esac
}
compose() {
    local role
    for role in "$@"; do
        case "$role" in
            postgres) echo "compose postgres" >> "$mock_storage/events"; echo new-postgres > "$mock_storage/postgres-image"; echo created > "$mock_storage/postgres-status" ;;
            backend|frontend|scheduler|source_scheduler)
                echo "compose $role" >> "$mock_storage/events"
                if [[ $role == frontend ]]; then echo new-web; else echo new-api; fi > "$mock_storage/$role-image"
                echo created > "$mock_storage/$role-status" ;;
        esac
    done
}
mock_docker() {
    local role last key backup arg
    last="${!#}"
    case "$1" in
        compose) : ;;
        volume) printf '%s\n' "$maintenance_volume" ;;
        container) printf '%s\n' mock_postgres ;;
        ps) : ;;
        exec)
            case " $* " in
                *sha256sum*) cat "$mock_storage/binaries" ;;
                *'-f - '*) cat >/dev/null; cat "$mock_storage/inventory" ;;
                *psql*) read -r key; [[ "$key" == *pg_try_advisory_lock* ]] || return 1; echo t; cat >/dev/null ;;
                *) fail 'unmocked exec' ;;
            esac ;;
        start|stop)
            role=${last#mock_}
            echo "$1 $role" >> "$mock_storage/events"
            if [[ $1 == start ]]; then echo running; else echo exited; fi > "$mock_storage/$role-status" ;;
        run)
            case " $* " in
                *pg_controldata*) printf 'Database system identifier: %s\nDatabase cluster state: %s\n' "$(cat "$mock_storage/control-id")" "$(cat "$mock_storage/control-state")" ;;
                *recovery_metadata*)
                    for arg in "$@"; do case "$arg" in type=bind,src=*,dst=/backup,readonly) backup=${arg#type=bind,src=}; backup=${backup%,dst=/backup,readonly};; esac; done
                    cmp -s "$backup/inventory" "$dir/maintenance-active/before.jsonl" ;;
                *) fail 'unmocked run';;
            esac ;;
        *) fail "unmocked docker $1";;
    esac
}
switch_maintenance
