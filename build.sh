#!/bin/bash
# build.sh : burl as one static file, out/curl, on Linux.
# Needs Blood 0.0.19, clang 16 or newer, lld, cmake, ninja, musl-tools and the headers of a C++ library. The
# first build fetches and compiles the TLS library, which takes about a minute.
set -euo pipefail; cd "$(dirname "$0")"; mkdir -p out
# A fresh machine has none of the packages the lock names.
blood pkg fetch > /dev/null

a=$(uname -m); m=${MUSL:-/usr/lib/$a-linux-musl}; [ -f "$m/libc.a" ] || { echo "no libc.a in $m; install musl-tools or set MUSL" >&2; exit 1; }
t=${TLS_DIR:-work/tls}; tls/build.sh "$t" & tls=$!
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT; blood build burl.main --emit ir -o "$w/ir"; mkdir "$w/o"
# Blood's crash reporter costs seven system calls at every start. Without it a crash ends the program with
# its signal, as in any C program. Its block cache reads the environment and maps 2 MB before the first
# allocation; the edit leaves the state that BLOOD_RT_NOCACHE=1 would.
sed -i '/^@llvm.global_ctors = /d' "$w"/ir/*.ll
grep -q '^@__blood_rt_tls = .*{ i64 4294967296, ' "$w"/ir/*-rt.ll || { echo "the runtime's thread state has moved; look at this script" >&2; exit 1; }
sed -i '/^@__blood_rt_tls = /s/{ i64 4294967296, /{ i64 6979321856, /' "$w"/ir/*-rt.ll
flags=$(sed -n 's/^cflags: //p' "$w/ir/MANIFEST.txt")
ls "$w"/ir/*.ll | xargs -P "$(nproc)" -I{} sh -c 'clang -w -c '"$flags"' -flto=full "$1" -o "$2/$(basename "$1").o"' _ {} "$w/o"
[ "$a" != x86_64 ] || for c in mem alloc; do clang -O2 -march=x86-64-v3 -fPIC -fno-builtin -c static/$c.c -o "$w/o/$c.o"; done
wait $tls
# The addresses change at every start and the tables are read-only after it, as in a dynamic program.
clang -O2 $(grep -o -- '-march=[^ ]*' <<< "$flags") -flto=full -fuse-ld=lld -static-pie -nostdlib -Wl,--gc-sections -Wl,-O2 -Wl,-s -Wl,--build-id=none -Wl,-z,relro -Wl,-z,now -Wl,--pack-dyn-relocs=relr \
  "$m/rcrt1.o" "$m/crti.o" "$w"/o/*.o "$t/tls.a" "$m/libc.a" "$(clang --print-libgcc-file-name)" "$m/crtn.o" -o out/curl
! readelf -d out/curl | grep -q NEEDED
