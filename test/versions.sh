#!/bin/bash
# burl against versions of curl that no system here ships: builds each one the way Debian does and runs the
# comparisons against it. Two versions take about two minutes with 16 processors, building included.
# usage (root, throwaway container with Debian 13, after setup.sh and ./build.sh): versions.sh VERSION...
# The builds stay in work/curls, the full reports in work/reports.
set -u; cd "$(dirname "$0")/.."; [ $# -gt 0 ] && [ -x out/curl ] || { sed -n 2,6p "$0"; exit 2; }
command -v brotli >/dev/null || apt-get install -y -qq brotli libbrotli-dev libzstd-dev libidn2-dev >/dev/null
mkdir -p work/curls work/reports; bad=0
build() {
  local d=$PWD/work/curls/$1; [ -x "$d/curl" ] && return; rm -rf "$d"; mkdir -p "$d/src"; cd "$d/src"
  curl -fsSL --retry 3 "https://curl.se/download/curl-$1.tar.xz" | tar xJ --strip 1 || { echo "$1: no source"; return 1; }
  { ./configure --quiet --with-openssl --with-nghttp2 --with-zlib --with-brotli --with-zstd --with-libidn2 --without-libpsl \
      --disable-ldap --disable-shared --enable-static --disable-docs --disable-manual \
      --with-ca-bundle=/etc/ssl/certs/ca-certificates.crt --with-ca-path=/etc/ssl/certs && make -s -j8; } > "$d/log" 2>&1
  cp src/curl "$d/curl" || { echo "$1: didn't build, see $d/log"; return 1; }
}
one() {
  local t=$1 v=$2 r; CURL=$PWD/work/curls/$v/curl python3 test/$t.py out/curl > "work/reports/$v.$t" 2>&1; r=$?
  echo "$v, $t: $(grep 'identical\|alike\|leave the same' "work/reports/$v.$t" | tail -1)"; [ $r = 0 ]
}
export -f build one
printf '%s\n' "$@" | xargs -P 3 -I{} bash -c 'build {}' || exit 1
# Two at a time: more would disturb the time limits that some of these compare.
for v; do for t in connect compare tls files edges; do echo "$t $v"; done; done | xargs -P 2 -L1 bash -c 'one "$1" "$2"' _ || bad=1
exit $bad
