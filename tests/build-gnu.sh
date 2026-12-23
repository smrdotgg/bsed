#!/bin/bash
# Builds the GNU sed that bsed is compared with, as distributions do: with the C library's regular
# expressions.
#
# usage: tests/build-gnu.sh OUT
#
# CACHE has the same meaning as for gnu.sh.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$1
version=4.10
sum=b8e72182b2ec96a3574e2998c47b7aaa64cc20ce000d8e9ac313cc07cecf28c7
cache=${CACHE:-$here/../build/gnu}
mkdir -p "$cache"; cache=$(cd "$cache" && pwd)
tar=$cache/sed-$version.tar.xz
for from in https://ftp.gnu.org/gnu https://mirrors.kernel.org/gnu https://ftpmirror.gnu.org/gnu; do
    [ -f "$tar" ] || curl -fsSL --connect-timeout 15 --retry 2 -o "$tar" "$from/sed/sed-$version.tar.xz" || rm -f "$tar"
done
echo "$sum  $tar" | sha256sum -c --quiet
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
tar -xJf "$tar" -C "$work"
mkdir "$work/build"
cd "$work/build"
"../sed-$version/configure" -q --disable-nls --without-included-regex
make -s -j"$(nproc)" > make.log 2>&1 || { tail -40 make.log >&2; exit 1; }
cd - > /dev/null
cp "$work/build/sed/sed" "$out"
