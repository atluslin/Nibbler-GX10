#!/usr/bin/env bash
# Build on GX10, or stage an existing ARM64 CMake release build.
set -euo pipefail
cd "$(dirname "$0")"
build="${BUILD_DIR:-$PWD/build-gx10}"
out="${OUTPUT_DIR:-$PWD/dist}"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
case "${1:-}" in
  --from-build) test -f "$build/cmake_install.cmake";;
  "") BUILD_DIR="$build" PREFIX="$tmp/native" bash gx10/build.sh --compile-only;;
  *) echo 'Usage: bash package.sh [--from-build]' >&2;exit 2;;
esac
p="$tmp/package"
base="$p/usr/lib/nibbler-gx10"
doc="$p/usr/share/doc/nibbler-gx10"
mkdir -p "$out" "$p/DEBIAN" "$p/usr/bin" "$p/usr/lib/systemd/user" "$base/gx10" "$doc"
install -m644 packaging/control "$p/DEBIAN/control"
install -m755 packaging/nibbler-gx10 "$p/usr/bin/"
install -m644 packaging/nibbler-gx10.service "$p/usr/lib/systemd/user/"
cp -a docs/. "$doc/"
cp -a web installer "$base/"
cp -a gx10/*.py gx10/*.sh "$base/gx10/"
rm -f "$base/gx10/build.sh"
find "$base" -type d -name __pycache__ -prune -exec rm -rf '{}' +
cmake --install "$build" --prefix "$base" --strip
version=$(awk '/^Version:/{print $2}' packaging/control)
for exe in "$base"/bin/{gx10-check,gx10-probe,nibbler,nibbler-run};do
  LC_ALL=C readelf -h "$exe" |grep -E 'Machine:.*AArch64' >/dev/null
  if readelf -d "$exe"|grep -E 'RUNPATH|RPATH';then exit 1;fi
done
grep -aFq "nibbler $version " "$base/bin/nibbler" || grep -aFq "$version" "$base/bin/nibbler"
python3 -B gx10/test_models.py
python3 -B tests/test_spark.py
bash tests/test-config.sh "$p"
(
cd "$p"
{
echo "Nibbler GX10 $version / Linux ARM64 / sm_121a"
echo 'Upstream: https://github.com/HelgeMagnusKeck/Nibbler/tree/3bf184a49ffbdcd3399409a2312cc139c86b1cbb'
echo 'Dual checkpoint launcher and Chinese WebUI. No model weights or NVIDIA driver included.'
sha256sum usr/lib/nibbler-gx10/bin/*
} >usr/share/doc/nibbler-gx10/build-info.txt
find usr -type f -print0|LC_ALL=C sort -z|xargs -0 md5sum >DEBIAN/md5sums
sed -i "s/^Installed-Size:.*/Installed-Size: $(du -sk usr|cut -f1)/" DEBIAN/control
)
deb="$out/nibbler-gx10_${version}_arm64.deb"
dpkg-deb --root-owner-group -Zxz -z5 -b "$p" "$deb"
sha256sum "$deb"
