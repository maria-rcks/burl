#!/bin/bash
# static/musl.sh DIR : the C library musl, as DIR/lib and DIR/include. Says nothing when it's there already.
set -euo pipefail
VERSION=1.2.6
SHA256=d585fd3b613c66151fc3249e8ed44f77020cb5e6c1e635a616d3f9f82460512a
key="$(sha256sum < "$0" | cut -d' ' -f1)"; mkdir -p "$1"; cd "$1"
! command -v flock > /dev/null || { exec 9> lock; flock 9; } # one build at a time in this folder
[ "$(cat key 2> /dev/null)" = "$key" ] && [ -f lib/libc.a ] && exit 0
rm -rf src lib include key; mkdir src
# musl's own server is slow at times. The checksum makes sure that a copy is as good.
for from in https://musl.libc.org/releases https://distfiles.alpinelinux.org/distfiles/edge https://sources.buildroot.net/musl; do
  [ -f musl.tar.gz ] && echo "$SHA256  musl.tar.gz" | sha256sum -c --status && break
  curl -fsSL --connect-timeout 5 -m 20 "$from/musl-$VERSION.tar.gz" -o musl.tar.gz || true
done
echo "$SHA256  musl.tar.gz" | sha256sum -c --quiet
tar xzf musl.tar.gz -C src --strip-components=1; at=$PWD; cd src
CC=clang CFLAGS="-O2 -fPIE -ffunction-sections -fdata-sections -ffile-prefix-map=$PWD=musl" ./configure --prefix="$at" --syslibdir="$at/lib" --disable-shared --disable-wrapper > ../build.log 2>&1
make -j"$(nproc)" install >> ../build.log 2>&1 || { tail -30 ../build.log >&2; exit 1; }
cd ..; rm -rf src; echo "$VERSION" > version; echo "$key" > key
