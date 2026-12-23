#!/bin/sh
# Builds bsed as it is in releases. On Linux it then needs no shared libraries, so it starts a third
# faster and runs on any distribution.
#
# usage: ./build.sh [OUT]
set -eu
out=${1:-bsed}
if [ "$(uname)" = Linux ]; then
    # Blood has no option for this, but lets a script do the linking.
    clang=${BLOOD_CC:-clang}
    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    cat > "$tmp/clang" <<END
#!/bin/sh
for a in "\$@"; do
    case "\$a" in -c | -S | -E | --version | -v | -print-* | --print-*) exec "$clang" "\$@" ;; esac
done
exec "$clang" "\$@" -static-pie
END
    chmod +x "$tmp/clang"
    export BLOOD_CC="$tmp/clang"
fi
blood build --release -o "$out"
