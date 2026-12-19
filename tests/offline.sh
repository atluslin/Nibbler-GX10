#!/usr/bin/env bash
# Exercise the release wrappers without installing a package or running a GPU.
set -euo pipefail
cd "$(dirname "$0")/.."
unset NIBBLER_API_KEY GX10_CHECKPOINT HOST PORT MODELS
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
export PYTHONDONTWRITEBYTECODE=1
for f in gx10/*.sh tests/*.sh package.sh packaging/nibbler-gx10; do bash -n "$f"; done
node --check web/app.js
python3 - <<'PY'
import ast, pathlib, json
for folder in ('gx10','web','tests'):
    for p in pathlib.Path(folder).glob('*.py'):
        ast.parse(p.read_text(), filename=str(p))
json.loads(pathlib.Path('installer/models.json').read_text())
PY
python3 -B gx10/test_models.py
python3 -B tests/test_spark.py
mkdir -p "$stage/usr/bin" "$stage/usr/lib/nibbler-gx10"
install -m755 packaging/nibbler-gx10 "$stage/usr/bin/"
cp -R gx10 installer "$stage/usr/lib/nibbler-gx10/"
bash tests/test-config.sh "$stage"
