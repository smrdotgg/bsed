#!/bin/bash
# Runs the tests of GNU sed against another sed.
#
# usage: tests/gnu.sh SED [NAME...]
#
# The tests come from the release tarball, which is downloaded once. Needs perl, a C compiler
# and localedef.
# Settings, as environment variables:
#   CACHE  where to keep the download (build/gnu)
#   JOBS   tests to run at once (one per core)
#   LIMIT  seconds one test may take (120)
#   VERSION  which release has the tests, 4.9 or 4.10 (4.10)
set -eu
here=$(cd "$(dirname "$0")" && pwd)
exe=$(realpath -- "$1"); shift
[ -x "$exe" ] || { echo "$exe: not a program" >&2; exit 2; }
version=${VERSION:-4.10}
case $version in
    4.9) sum=6e226b732e1cd739464ad6862bd1a1aba42d7982922da7a53519631d24975181 ;;
    4.10) sum=b8e72182b2ec96a3574e2998c47b7aaa64cc20ce000d8e9ac313cc07cecf28c7 ;;
    *) echo "unknown version $version" >&2; exit 2 ;;
esac
cache=${CACHE:-$here/../build/gnu}
mkdir -p "$cache"; cache=$(cd "$cache" && pwd)
tar=$cache/sed-$version.tar.xz
for from in https://ftp.gnu.org/gnu https://mirrors.kernel.org/gnu https://ftpmirror.gnu.org/gnu; do
    [ -f "$tar" ] || curl -fsSL --connect-timeout 15 --retry 2 -o "$tar" "$from/sed/sed-$version.tar.xz" || rm -f "$tar"
done
echo "$sum  $tar" | sha256sum -c --quiet
top=$cache/sed-$version
[ -d "$top" ] || tar -xJf "$tar" -C "$cache"

# Locales with one, two and more bytes for a character.
if [ ! -d "$cache/locale" ]; then
    mkdir "$cache/locale"
    for l in en_US:UTF-8:en_US.UTF-8 ru_RU:UTF-8:ru_RU.UTF-8 fr_FR:UTF-8:fr_FR.UTF-8 fr_FR:ISO-8859-1:fr_FR \
        el_GR:ISO-8859-7:el_GR.iso88597 ja_JP:SHIFT_JIS:ja_JP.shiftjis ja_JP:EUC-JP:ja_JP.eucJP; do
        IFS=: read -r source charmap name <<<"$l"
        # It warns about Shift JIS, which doesn't have a backslash.
        localedef -c -i "$source" -f "$charmap" "$cache/locale/$name" 2>/dev/null || true
        [ -d "$cache/locale/$name" ] || echo "no locale $name" >&2
    done
fi

work=$(mktemp -d "$cache/run.XXXXXX")
trap 'chmod -R u+w "$work"; rm -rf "$work"' EXIT
mkdir "$work/sed" "$work/testsuite"
ln -s "$exe" "$work/sed/sed"
# Two helpers of the suite, which there use parts of GNU sed.
${CC:-cc} -o "$work/testsuite/get-mb-cur-max" "$here/mbchars.c"
ln -s get-mb-cur-max "$work/testsuite/test-mbrtowc"
: > "$work/config.h"

run() {
    name=$1; log=$work/$name.log
    mkdir "$work/$name.tmp"; cd "$work"
    export srcdir=$top top_srcdir=$top abs_srcdir=$top abs_top_srcdir=$top abs_top_builddir=$work built_programs=sed
    export CONFIG_HEADER=$work/config.h SED_TEST_NAME=$name
    export VERSION=$version PACKAGE_VERSION=$version PACKAGE_BUGREPORT=bug-sed@gnu.org PERL=perl AWK=awk CC=${CC:-cc} SHELL=/bin/bash MAKE=make
    export LOCALE_FR=fr_FR LOCALE_FR_UTF8=fr_FR.UTF-8 LOCALE_JA=ja_JP.eucJP LOCPATH=$cache/locale
    export VERBOSE=yes LC_ALL=C TMPDIR=$work/$name.tmp PATH=$work/sed:$PATH
    f=$top/testsuite/$name
    . "$top/testsuite/envvar-check"
    set +e
    case $name in
        *.pl) timeout -k 5 "${LIMIT:-120}" perl -w -I"$top/testsuite" -MCuSkip -MCoreutils "-MCuTmpdir qw($name)" "$f" ;;
        *) timeout -k 5 "${LIMIT:-120}" bash "$f" ;;
    esac >"$log" 2>&1 9>&2 </dev/null
    code=$?
    case $code in
        0) echo "PASS $name" ;;
        77) echo "SKIP $name: $(grep -h 'skipped test' "$log" | sed 's/.*skipped test: //' | tail -1)" ;;
        *) echo "FAIL $name (exit $code)"; tail -n "${LOG_LINES:-15}" "$log" | sed 's/^/    /' ;;
    esac
}
export -f run
export work top version cache

# The names that the suite's own list has.
if [ $# = 0 ]; then set -- $(grep -oE '^(T \+=|T =)?[[:space:]]+testsuite/[A-Za-z0-9-]+\.(sh|pl)[[:space:]]' "$top/testsuite/local.mk" | grep -oE '[A-Za-z0-9-]+\.(sh|pl)' | sort -u); fi
printf '%s\n' "$@" | xargs -P "${JOBS:-$(nproc)}" -I{} bash -c 'run {} > "$work/{}.result"'
cat "$work"/*.result > "$work/all"
grep -v '^    ' "$work/all" | grep '^PASS' || true
grep -v '^PASS' "$work/all" || true
echo "$(grep -c ^PASS "$work/all" || true) pass, $(grep -c ^FAIL "$work/all" || true) fail, $(grep -c ^SKIP "$work/all" || true) skipped"
! grep -q ^FAIL "$work/all"
