#!/bin/bash
# Builds other versions of sed, to compare with. For throwaway machines: this runs their build scripts.
#
# usage: bench/rivals.sh DIR
#
# Leaves one executable per program in DIR, and builds only those that aren't there yet. Needs a C
# compiler, Rust, Blood and git.
set -u
mkdir -p "$1"; dir=$(cd "$1" && pwd); work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
jobs=$(getconf _NPROCESSORS_ONLN)

fetch() { # REPO COMMIT
    git init -q "$work/${1##*/}" && cd "$work/${1##*/}" && git fetch -q --depth 1 "https://github.com/$1" "$2" && git checkout -q FETCH_HEAD
}
unpack() { # URL
    mkdir -p "$work/src" && curl -fsSL --retry 3 -o "$work/${1##*/}" "$1" && tar -xf "$work/${1##*/}" -C "$work/src" && cd "$work/src/$(basename "${1##*/}" | sed 's/\.tar.*//')"
}

gnu-4.10() { unpack https://ftp.gnu.org/gnu/sed/sed-4.10.tar.xz && ./configure --quiet --disable-nls && make -s -j"$jobs" && cp sed/sed "$dir/gnu-4.10"; }
ripgsed() { fetch small-gear-lab/ripgsed b9aaeefb2fe4e3a6ec9b961b39e4577bc58623d8 && cargo build -q --release && cp target/release/ripgsed "$dir/ripgsed"; }
sedes() { fetch jasisz/sedes 47d38a1a2a45f108c285f867087266361c4893a5 && cargo build -q --release && cp target/release/sedes "$dir/sedes"; }
fast-sed() {
    fetch jagprog5/fast-sed a24ecf9b04e857bc899406bc63f9ce56758b40eb && git submodule update -q --init --recursive --depth 1 && ./build.sh &&
    rm -rf "$dir/.fast-sed" && cp -r dist "$dir/.fast-sed" && printf '#!/bin/sh\nexec "%s" "$@"\n' "$dir/.fast-sed/sed" > "$dir/fast-sed"
}
uutils-0.3() { fetch uutils/sed 1ad1dcf37832c9899d5d63296de86510f8c07805 && cargo build -q --release && cp "$(find target/release -maxdepth 1 -type f -name 'sed*' -perm -u+x | head -1)" "$dir/uutils-0.3"; }
red-1.0.2() { fetch uutils/red f18ab518e41e98ab0d2ad72e54a342ddb7b1ca43 && cd red && cargo build -q --release && cp "$(find . .. -path '*release/red' -type f | head -1)" "$dir/red-1.0.2"; }
sed-rs-3.0.0() { fetch quinnjr/sed-rs 4c88f55e086ba2fd9ecffb20a27d25437f6dc0e0 && cargo build -q --release && cp target/release/sed "$dir/sed-rs-3.0.0"; }
busybox-1.38() {
    unpack https://busybox.net/downloads/busybox-1.38.0.tar.bz2 && make -s allnoconfig &&
    sed -i.old -e 's/^# CONFIG_SED is not set/CONFIG_SED=y/' -e 's/^# CONFIG_LFS is not set/CONFIG_LFS=y/' -e 's/^# CONFIG_LONG_OPTS is not set/CONFIG_LONG_OPTS=y/' .config &&
    (yes '' | make -s oldconfig >/dev/null; true) && make -s -j"$jobs" && cp busybox "$dir/.busybox" && printf '#!/bin/sh\nexec "%s" sed "$@"\n' "$dir/.busybox" > "$dir/busybox-1.38"
}
toybox-0.8.15() { unpack https://landley.net/toybox/downloads/toybox-0.8.15.tar.gz && make -s sed && cp sed "$dir/toybox-0.8.15"; }
unix-v7() { fetch dspinellis/sed-research-v7 ed1a4492944e128ec8eb0141efc036383b55b69f && make -s && cp sed "$dir/unix-v7"; }
blood-example() { git clone -q --depth 1 -b v0.0.19 https://github.com/anomalyco/blood "$work/blood" && cd "$work/blood/apps/bsed" && blood build --release -o "$dir/blood-example"; }
# The BSD one comes with macOS.
bsd() { [ "$(uname)" = Darwin ] && ln -s /usr/bin/sed "$dir/bsd"; }

for one in gnu-4.10 ripgsed sedes fast-sed uutils-0.3 red-1.0.2 sed-rs-3.0.0 busybox-1.38 toybox-0.8.15 unix-v7 blood-example bsd; do
    [ -e "$dir/$one" ] && continue
    (set -e; "$one") >"$work/$one.log" 2>&1
    if [ -e "$dir/$one" ]; then [ "$one" = bsd ] || chmod +x "$dir/$one"; echo "built $one"; else echo "can't build $one:"; tail -5 "$work/$one.log"; fi
done
exit 0
