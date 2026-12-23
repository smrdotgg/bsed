#!/bin/sh
# Builds bsed as it is in releases: so that it starts sooner than after a plain `blood build`. On Linux it
# then needs no shared libraries either, and runs on any distribution.
#
# usage: ./build.sh [OUT]
set -eu
out=${1:-bsed}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
add=
if [ "$(uname)" = Linux ]; then
    clang=${BLOOD_CC:-clang}
    # Blood's runtime asks this whether there are other threads when it starts, and reads a file to
    # be safe if it gets no answer. The C library's own never has one in a static program.
    cat > "$tmp/dlsym.c" <<END
extern char __libc_single_threaded __attribute__((weak));
void *dlsym(void *in, const char *name) {
    const char *known = "__libc_single_threaded";
    while (*known && *known == *name) known++, name++;
    return *known == *name ? &__libc_single_threaded : 0;
}
END
    "$clang" -O2 -fPIC -c "$tmp/dlsym.c" -o "$tmp/dlsym.o"
    add="'$tmp/dlsym.o' -static-pie"
elif [ "$(uname) $(uname -m)" = "Darwin arm64" ]; then
    clang=${BLOOD_CC:-cc}
    "$clang" -c macos/lazy.s -o "$tmp/lazy.o"
    # With one namespace for all libraries, those functions that remain are found in half the time.
    add="'$tmp/lazy.o' -Wl,-flat_namespace"
fi
if [ -n "$add" ]; then
    # Blood has no option for these, but lets a script do the linking.
    cat > "$tmp/clang" <<END
#!/bin/sh
for a in "\$@"; do
    case "\$a" in -c | -S | -E | --version | -v | -print-* | --print-*) exec "$clang" "\$@" ;; esac
done
exec "$clang" "\$@" $add
END
    chmod +x "$tmp/clang"
    export BLOOD_CC="$tmp/clang"
fi
blood build --release -o "$out"
