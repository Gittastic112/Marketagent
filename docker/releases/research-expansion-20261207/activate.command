#!/bin/bash
# Local operator entry point. No configuration or identity values are printed.
set -euo pipefail
umask 077
root="$(cd "$(dirname "$0")" && pwd -P)"
runtime="$(command -v node || true)"
if [[ -z "$runtime" ]] || ! "$runtime" -e 'process.exit(Number(process.versions.node.split(".")[0]) >= 22 ? 0 : 1)' >/dev/null 2>&1; then
  runtime=/Applications/ChatGPT.app/Contents/Resources/node
fi
[[ -x "$runtime" ]] || { echo "Node.js 22 or newer is required." >&2; exit 1; }
exec "$runtime" "$root/activate.mjs" "$@"
