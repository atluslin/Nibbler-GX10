#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
source "$root/gx10/runtime.sh"
args=(--models "$MODELS" --ctx "${CTX:-32768}" --slots "${SLOTS:-1}" --kv-gib "${KV_GIB:-4}" --no-image-fetch)
case "${VISION:-0}" in 0) args+=(--no-vision);; 1) args+=(--vision);; *) echo 'VISION must be 0 or 1'; exit 2;; esac
case "${VERIFY:-0}" in 0) check=--check;; 1) check=--verify;; *) echo 'VERIFY must be 0 or 1'; exit 2;; esac
python3 "$root/gx10/models.py" "$MODELS" "$check"
"$bin/gx10-probe"
echo "GX10_PRESET=${GX10_PRESET:-standard}  ${gx_perf[*]}"
args+=("${gx_perf[@]}")
args+=(--host "${HOST:-0.0.0.0}" --port "${PORT:-8085}")
"$bin/nibbler" "${args[@]}" --plan
exec "$bin/nibbler" "${args[@]}"
