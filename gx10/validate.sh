#!/usr/bin/env bash
# Exercise host code with the real tokenizer and the upstream simulation backend.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
source "$root/gx10/runtime.sh"
export PORT="${PORT:-18085}"
python3 -B "$root/gx10/test_models.py"
for n in 1 2 8; do NIBBLER_IO_THREADS=$n "$bin/gx10-check"; done
python3 "$root/gx10/models.py" "$MODELS" --tokenizer-only --verify
python3 "$root/gx10/regression.py"
log=$(mktemp)
export NIBBLER_API_KEY="$(python3 -c 'import secrets;print(secrets.token_hex(24))')"
"$bin/nibbler" --fake --models "$MODELS" --host 127.0.0.1 --port "$PORT" --slots 2 >"$log" 2>&1 &
pid=$!
cleanup(){
    local rc=$?
    kill "$pid" 2>/dev/null || true
    wait "$pid" || true
    if ((rc!=0)); then cat "$log" >&2; fi
    rm -f -- "$log"
}
trap cleanup EXIT
for i in {1..150}; do
    kill -0 "$pid" 2>/dev/null || exit 1
    if grep -q 'fake engine,' "$log"; then
        python3 "$root/gx10/smoke.py" --expect fake --extended
        exit 0
    fi
    sleep .2
done
echo 'Timeout waiting for simulation service' >&2
exit 1
