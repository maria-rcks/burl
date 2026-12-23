#!/bin/sh
# Says whether an installed burl knows the curl on this machine, and notes curl's version beside it, so that burl
# doesn't have to look into curl's file at every call. Worth running again after an update of curl; without it
# burl still notices, and is a little slower. Run it as the owner of burl, or as root. usage: check-version.sh [BURL]
set -eu; b=${1:-$(dirname "$0")/out/curl}; "$b" --built-with
line=$("$b" --built-with | sed -n '2s/^\(.*\) is \([0-9.]*\), which it follows\.$/\2 \1/p')
[ -n "$line" ] || exit 1
note="$(stat -L -c '%s %.9Y %i %.9Z' "${line#* }") ${line%% *}"
# burl looks beside the path it was called by, which may be a link.
for f in "$b" "$(realpath "$b")"; do
  ln -sfn "$note" "$f.for"
  case $(stat -L -c %A "$(dirname "$f")") in ?????w*|????????w*) echo "Others may write to $(dirname "$f"), so burl won't trust the note there." ;; esac
done
