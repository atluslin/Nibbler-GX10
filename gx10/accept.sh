#!/usr/bin/env bash
# Full on-device acceptance: never starts FakeEngine. Run with the service stopped.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
source "$root/gx10/runtime.sh"
export PORT="${PORT:-18086}"
export CTX=32768 SLOTS=1 KV_GIB=4 VISION=0
export NIBBLER_API_KEY="$(python3 -c 'import secrets;print(secrets.token_hex(24))')"
state="${GX10_LOG_HOME:-${XDG_STATE_HOME:-$HOME/.local/state}/nibbler-gx10}"
mkdir -p -- "$state"
logdir=$(mktemp -d "$state/gx10-run.XXXXXXXX")
printf 'Logs: %s\n' "$logdir"
pid=""
cleanup(){
    local rc=$?
    if [[ -n "$pid" ]]; then
        kill "$pid" 2>/dev/null || true
        wait "$pid" || true
    fi
    if ((rc!=0)); then
        if [[ -f $logdir/api.log ]]; then tail -30 "$logdir/api.log" >&2;fi
        echo "FAILED. Check $logdir" >&2
    fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM
{
    uname -srmo
    free -h
    nvidia-smi --query-gpu=name,driver_version --format=csv || true
    "$bin/gx10-check"
    "$bin/gx10-probe"
} 2>&1 | tee "$logdir/system.log"
python3 "$root/gx10/models.py" --verify "$MODELS" 2>&1 | tee "$logdir/files.log"
args=(--models "$MODELS" --ctx "$CTX" --kv-gib "$KV_GIB")
"$bin/nibbler" "${args[@]}" --slots 1 --no-vision --plan | tee "$logdir/plan.json"
# Keep the boot tests sequential. Both modes load all weights but differ in decoding.
for mode in baseline draft; do
    extra=()
    if [[ $mode == baseline ]]; then extra+=(--no-draft);fi
    "$bin/nibbler-run" "${args[@]}" "${extra[@]}" --chat 'What is 17 + 25? Reply with the digits only.' \
        --seed 42 --temp 0 -n 48 2>&1 | tee "$logdir/$mode.log"
    if grep -q 'WARNING: dense_w4 is OFF' "$logdir/$mode.log"; then
        echo "W4 was disabled during $mode. Check the side file and log." >&2
        exit 1
    fi
    if ! grep -Eq '^text:[[:space:]]*42([^0-9]|$)' "$logdir/$mode.log"; then
        echo "Expected 42 at the start of the answer. Inspect the model output in $mode.log." >&2
        exit 1
    fi
done
"$bin/nibbler" "${args[@]}" --slots 1 --no-vision --host 127.0.0.1 --port "$PORT" >"$logdir/api.log" 2>&1 &
pid=$!
for ((i=0; i<900; i++));do
    kill -0 "$pid" 2>/dev/null || exit 1
    if grep -q 'nibbler: engine, ' "$logdir/api.log";then
        if grep -q 'WARNING: dense_w4 is OFF' "$logdir/api.log"; then
            echo "W4 was disabled during API startup" >&2
            exit 1
        fi
        python3 "$root/gx10/smoke.py" --expect cuda --extended 2>&1 | tee "$logdir/http.log"
        echo 'PASS: GB10 probe, verified weights, two generation modes and local CUDA API.'
        exit 0
    fi
    sleep 1
done
echo "No server startup in 900 seconds" >&2
exit 1
