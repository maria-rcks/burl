#!/bin/sh
# Says whether an installed burl knows the curl on this machine, and notes curl's version beside it, so that burl
# doesn't have to look into curl's file at every call. Worth running again after an update of curl; without it
# burl still notices, and is a little slower. usage: check-version.sh [BURL]
set -eu; b=${1:-$(dirname "$0")/out/curl}; "$b" --built-with
line=$("$b" --built-with | sed -n '2s/^\(.*\) is \([0-9.]*\), which it follows\.$/\2 \1/p')
[ -n "$line" ] || exit 1
c=$(realpath "${line#* }"); note="$(stat -L -c %s "$c") $(date -r "$c" +%s%N) ${line%% *}"
# burl looks beside the path it was called by, which may be a link.
for f in "$b" "$(realpath "$b")"; do ln -sfn "$note" "$f.for"; done
