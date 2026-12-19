#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -s)-$(uname -m) == Linux-aarch64 ]] || { echo "Native build needs Linux aarch64";exit 1; }
export CXX="${CXX:-g++-14}"
export CUDAHOSTCXX="${CUDAHOSTCXX:-$CXX}"
if [[ -n ${CUDA_HOME:-} ]]; then
  [[ -x "$CUDA_HOME/bin/nvcc" ]] || { echo "No nvcc in CUDA_HOME=$CUDA_HOME"; exit 1; }
  export PATH="$CUDA_HOME/bin:$PATH"
fi
for tool in nvcc cmake ninja "$CXX" "$CUDAHOSTCXX"; do
  command -v "$tool" || { echo "Missing $tool" >&2; exit 1; }
done
nvcc --version
cmake --version
jobs=${JOBS:-4}
[[ $jobs =~ ^[1-9][0-9]*$ ]] || { echo "Invalid JOBS";exit 1; }
case "${1:-}" in
  --compile-only|--probe-only|"") ;;
  *) echo 'Usage: bash gx10/build.sh [--compile-only|--probe-only]'; exit 2;;
esac
bin="${BUILD_DIR:-build-gx10}"
cmake -S . -B "$bin" -G Ninja -DCMAKE_BUILD_TYPE=Release -DNIBBLER_RELEASE=ON \
  -DCMAKE_CXX_COMPILER="$(command -v "$CXX")" -DCMAKE_CUDA_HOST_COMPILER="$(command -v "$CUDAHOSTCXX")" \
  -DCMAKE_CUDA_COMPILER="$(command -v nvcc)" -DCMAKE_INSTALL_PREFIX="${PREFIX:-$HOME/.local/nibbler-gx10}"
cmake --build "$bin" --target gx10-probe --parallel "$jobs"
if [[ ${1:-} != --compile-only ]]; then "$bin/bin/gx10-probe"; fi
if [[ ${1:-} == --probe-only ]]; then exit 0; fi
cmake --build "$bin" --parallel "$jobs"
ctest --test-dir "$bin" --output-on-failure
cmake --install "$bin"
if [[ ${1:-} == --compile-only ]]; then echo 'GPU probe skipped. No CUDA runtime execution tested.'; fi
