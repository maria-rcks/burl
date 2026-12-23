#!/bin/bash
# tls/build.sh DIR : AWS-LC and tls.c for a static program with musl, as DIR/tls.a. Says nothing when it's
# there already. Needs clang, cmake, ninja, musl's headers in MUSL_INCLUDE and the headers of a C++ library
# and of Linux; on a Mac, where it uses the system's C library, only clang, cmake and ninja.
#
# A security fix: set the three lines below, run test/all.sh and commit. See docs/library.md.
set -euo pipefail
VERSION=5.19.0
COMMIT=99ba05918ab9a80159d7404f8aefc2c21fb668ed # what the tag v$VERSION names, for tls/check.sh
SHA256=c11806b5b53c781916d31e1e966ba68ee76d5c3ec30e0b11fab25702736a2929
here=$(cd "$(dirname "$0")" && pwd); mkdir -p "$1"; cd "$1"
! command -v flock > /dev/null || { exec 9> lock; flock 9; } # one build at a time in this folder
# The C library's version, from static/musl.sh or from the system's package.
musl=$(cat "${MUSL_INCLUDE:-/nowhere}/../version" 2> /dev/null || dpkg-query -W -f '${source:Upstream-Version}' musl-dev 2> /dev/null || echo unknown)
key=$( (cat "$here/build.sh" "$here/tls.c"; echo "$musl") | shasum -a 256 | cut -d' ' -f1); [ "$(cat key 2> /dev/null)" = "$key" ] && [ -f tls.a ] && exit 0
rm -rf src b shim linux tls.a key; mkdir src shim linux
[ -f aws-lc.tar.gz ] && [ "$(shasum -a 256 < aws-lc.tar.gz | cut -d' ' -f1)" = $SHA256 ] || curl -fsSL "https://github.com/aws/aws-lc/archive/refs/tags/v$VERSION.tar.gz" -o aws-lc.tar.gz
echo "$SHA256  aws-lc.tar.gz" | shasum -a 256 -c - > /dev/null
tar xzf aws-lc.tar.gz -C src --strip-components=1
# Without the prefix map the folder of the build would be in the error texts.
all="-ffunction-sections -fdata-sections -fstack-protector-strong -fPIC -ffile-prefix-map=$PWD=."; c=$all; cc=$all
if [ "$(uname)" = Linux ]; then
  a=$(uname -m); m=${MUSL_INCLUDE:-/usr/include/$a-linux-musl}; r=$(clang --print-resource-dir)/include; v=$(ls /usr/include/c++ | sort -V | tail -1)
  # The library's C++ needs only headers. Those of GNU expect glibc and ask it for a few things musl lacks.
  printf '#include_next <features.h>\n#undef __GLIBC_PREREQ\n#define __GLIBC_PREREQ(a, b) 0\n#define __locale_t locale_t\n' > shim/features.h
  ln -s /usr/include/linux /usr/include/asm-generic linux/; ln -s "/usr/include/$a-linux-gnu/asm" linux/asm
  c="$all -nostdinc -isystem $r -isystem $m -isystem $PWD/linux"
  cc="$all -nostdinc -nostdinc++ -isystem $PWD/shim -isystem /usr/include/c++/$v -isystem /usr/include/$a-linux-gnu/c++/$v -isystem $r -isystem $m -isystem $PWD/linux"
fi
# Random numbers come from the kernel. The library's second source times the processor, which takes 20 ms
# at each start and is there for FIPS.
cmake -GNinja -S src -B b -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DBUILD_TOOL=OFF \
  -DDISABLE_GO=ON -DDISABLE_PERL=ON -DBUILD_SHARED_LIBS=0 -DDISABLE_CPU_JITTER_ENTROPY=ON -DCMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY \
  -DCMAKE_C_FLAGS="$c" -DCMAKE_CXX_FLAGS="$cc" > build.log 2>&1 || { tail -30 build.log >&2; exit 1; }
ninja -C b ssl crypto >> build.log 2>&1 || { tail -30 build.log >&2; exit 1; }
[ "$(uname)" = Linux ] || musl=none
clang -O2 -Wall -Wextra -Werror $c -DCOMMIT="\"$COMMIT\"" -DMUSL="\"$musl\"" -Isrc/include -c "$here/tls.c" -o tls.o
if [ "$(uname)" = Linux ]; then printf 'create tls.a\naddlib b/ssl/libssl.a\naddlib b/crypto/libcrypto.a\naddmod tls.o\nsave\nend\n' | ar -M
else libtool -static -o tls.a tls.o b/ssl/libssl.a b/crypto/libcrypto.a; fi
rm -rf b; echo "$key" > key
