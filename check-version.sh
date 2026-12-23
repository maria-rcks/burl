#!/bin/sh
# Is the curl on this machine the version burl shows to servers? Run it before using burl in its place,
# and after every update of curl. usage: check-version.sh [CURL]
cd "$(dirname "$0")"
want=$(sed -n 's/.*VERSION: str = "\(.*\)"/\1/p' src/pinned.blood)
have=$("${1:-/usr/bin/curl}" --version | awk 'NR==1 {print $2}')
[ "$have" = "$want" ] || { echo "curl is $have, burl is for $want" >&2; exit 1; }
echo "ok: curl $have"
