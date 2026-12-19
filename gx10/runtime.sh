# Shared setup for the supported launcher and verification scripts.
# Source this file from Bash after setting root.
export PREFIX="${PREFIX:-$HOME/.local/nibbler-gx10}"
export MODELS="${MODELS:-$root/models}"
bin="$PREFIX/bin"
for tool in nibbler nibbler-run gx10-probe gx10-check; do
    if [[ ! -x "$bin/$tool" ]]; then
        echo "Missing $bin/$tool. Reinstall the nibbler-gx10 package." >&2
        exit 1
    fi
done
version_info=$("$bin/nibbler" --help)
if [[ $version_info != 'nibbler 0.4.4-gx10.1 '* ]]; then
    echo "Wrong nibbler version in $bin. Reinstall nibbler-gx10." >&2
    exit 1
fi
# Work with the files and settings we actually checked. Upstream developer
# switches may replace weights, bypass layers, or change the kernel set.
for var in "${!NIBBLER_@}"; do
    case "$var" in
        NIBBLER_API_KEY|NIBBLER_IO_THREADS) ;;
        *) echo "Ignoring $var in GX10 launcher." >&2; unset "$var";;
    esac
done

# Upstream v0.4.4 command line flags. Do not change existing installations silently.
gx_perf=()
case "${GX10_PRESET:-standard}" in
    standard) ;;
    edit) gx_perf=(--copy-wide 128 --qsa-key16 --snap-stride 8192);;
    fast) gx_perf=(--kv8 --prompt-chunk 16384 --prompt-r16 --prompt-hc2 --prompt-gdnc --prompt-k4x2 --prompt-a16 --prompt-k8-min 0 --copy-wide 128 --qsa-key16 --snap-stride 8192);;
    *) echo 'GX10_PRESET must be standard, edit or fast' >&2;exit 2;;
esac
