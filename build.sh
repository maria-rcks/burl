#!/bin/bash
# build.sh : burl as one static file, out/curl, on Linux. Two builds of the same source are the same file, with
# the same clang.
# Needs Blood 0.0.22, clang 16 or newer, lld, cmake, ninja, make and the headers of a C++ library. The first
# build fetches and compiles the C and the TLS library, which takes about a minute.
set -euo pipefail; cd "$(dirname "$0")"; mkdir -p out
# A fresh machine has none of the packages the lock names.
blood pkg fetch > /dev/null
# The C library and the TLS library are built from pinned sources, once, into work/.
a=$(uname -m); c=${MUSL_DIR:-work/musl}; t=${TLS_DIR:-work/tls}
(static/musl.sh "$c" && MUSL_INCLUDE=$(realpath "$c/include") tls/build.sh "$t") & tls=$!
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT; mkdir "$w/o"
# From a copy without Blood's cache: what an earlier build left there changes how the code is cut up.
cp -r src package.blood package.lock "$w/"
# A reproducible source identifier for standalone --version, including builds from tarballs.
export LC_ALL=C
source_id=$(sha256sum src/*.blood static/*.c package.blood package.lock | sha256sum | cut -c1-12)
sed -i "s/^priv const SOURCE_ID: str = \"development\"/priv const SOURCE_ID: str = \"$source_id\"/" "$w/src/version.blood"
(cd "$w" && blood build burl.main --emit ir -o "$w/ir" > /dev/null)
# Blood's crash reporter costs seven system calls at every start. Without it a crash ends the program with
# its signal, as in any C program. Its block cache reads the environment and maps 2 MB before the first
# allocation; the edit leaves the state that BLOOD_RT_NOCACHE=1 would.
sed -i '/^@llvm.global_ctors = /d' "$w"/ir/*.ll
# std/rt/mem.blood puts CACHE_SAN_INIT and CACHE_NOCACHE_ON in bits 31 and 29 of word 0.
# Only 0.0.22 starts with the 512-byte marker in bit 32. Recheck the flags on upgrades.
version=$(blood --version | cut -d' ' -f2)
tls_head='@__blood_rt_tls = hidden thread_local(initialexec) global'
case "$version $(grep -h '^@__blood_rt_tls = ' "$w"/ir/*-rt.ll)" in
  "0.0.22 $tls_head { i64, [63 x i64] } { i64 4294967296, [63 x i64] zeroinitializer }, align 16") initial=4294967296 ;;
  "0.0.23 $tls_head [512 x i8] zeroinitializer, align 16") initial=0 ;;
  *) echo "the runtime's thread state has moved; look at this script" >&2; exit 1 ;;
esac
tls_flags=$((initial | (1 << 31) | (1 << 29)))
sed -i "/^@__blood_rt_tls = /c\\$tls_head { i64, [63 x i64] } { i64 $tls_flags, [63 x i64] zeroinitializer }, align 16" "$w"/ir/*-rt.ll
# What happens without memory is in static/last.c.
grep -q '^define hidden void @__blood_trap_arena_out_of_memory(' "$w"/ir/*-rt.ll || { echo "the runtime's way to run out of memory has moved; look at this script" >&2; exit 1; }
sed -i 's/^define hidden void @__blood_trap_arena_out_of_memory(/define weak hidden void @__blood_trap_arena_out_of_memory(/' "$w"/ir/*-rt.ll
flags=$(sed -n 's/^cflags: //p' "$w/ir/MANIFEST.txt")
ls "$w"/ir/*.ll | xargs -P "$(nproc)" -I{} sh -c 'clang -w -c '"$flags"' -flto=full "$1" -o "$2/$(basename "$1").o"' _ {} "$w/o"
[ "$a" != x86_64 ] || for f in mem alloc; do clang -O2 -march=x86-64-v3 -fPIC -fno-builtin -c static/$f.c -o "$w/o/$f.o"; done
wait $tls
clang -O2 -fPIC -nostdlibinc -isystem "$c/include" -c static/last.c -o "$w/o/last.o"
clang -O2 -fPIC -nostdlibinc -isystem "$c/include" -isystem "$t/linux" -c static/early.c -o "$w/o/early.o"
m=$c/lib; strip=-Wl,-s; [ -z "${SYMBOLS:-}" ] || strip=
# The addresses change at every start and the tables are read-only after it, as in a dynamic program.
# What a call runs lies side by side, in the order of static/order.txt, so that fewer pages have to be loaded.
# Blood ends each name with a checksum of the function, which isn't in that list.
sed -n 's/^define [^@]*@"\{0,1\}\([^"(]*\).*/\1/p' "$w"/ir/*.ll | awk -F'$' 'NR == FNR { b = $0; if (NF > 2) sub(/[$][^$]*$/, "", b); all[b] = all[b] $0 "\n"; next } $0 in all { printf "%s", all[$0]; next } 1' - static/order.txt > "$w/order"
# SYMBOLS=1 keeps the names of the functions, for static/order.sh.
clang -O2 $(grep -o -- '-march=[^ ]*' <<< "$flags") -flto=full -fuse-ld=lld -static-pie -nostdlib -Wl,--gc-sections -Wl,-O2 $strip -Wl,--symbol-ordering-file="$w/order" -Wl,--no-warn-symbol-ordering -Wl,--build-id=none -Wl,-z,relro -Wl,-z,now -Wl,--pack-dyn-relocs=relr \
  "$m/rcrt1.o" "$m/crti.o" "$w"/o/*.o "$t/tls.a" "$m/libc.a" "$(clang --print-libgcc-file-name)" "$m/crtn.o" -o out/curl
! readelf -d out/curl | grep -q NEEDED
head -c 1024 out/curl | grep -aq blood-tool || { echo "the mark isn't at the start of the file" >&2; rm out/curl; exit 1; }
