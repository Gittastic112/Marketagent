#!/bin/bash
set -eu
umask 077
[[ $# -le 1 ]] || { echo 'Use --check, --apply or --rollback.' >&2; exit 1; }
dir=$(cd "$(dirname "$0")" && pwd -P)
node_bin=$(command -v node || echo /Applications/ChatGPT.app/Contents/Resources/node)
docker_bin=$(command -v docker || echo /Applications/Docker.app/Contents/Resources/bin/docker)
mode=--check
if [[ $# -eq 1 ]]; then mode="$1"; fi
exec "$node_bin" "$dir/activate.mjs" "$mode" "$docker_bin"
