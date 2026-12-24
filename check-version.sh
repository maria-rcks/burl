#!/bin/sh
# Says whether an installed burl knows the curl on this machine, and notes curl's version beside it, so that burl
# doesn't have to look into curl's file at every call. What curl answers to --version is kept there too, with the
# marks of every file it comes from. Worth running again after an update of curl; without it
# burl still notices, and is a little slower. Run it as the owner of burl, or as root. usage: check-version.sh [BURL]
set -eu; b=${1:-$(dirname "$0")/out/curl}; "$b" --built-with
line=$("$b" --built-with | sed -n '2s/^\(.*\) is \([0-9.]*\), which it follows\.$/\2 \1/p')
[ -n "$line" ] || exit 1
# Ubuntu's own stat cuts the times short.
stat=$(command -v gnustat || echo stat); curl=${line#* }; marks() { "$stat" -L -c '%s %.9Y %i %.9Z' "$1"; }
note="$(marks "$curl") ${line%% *}"
# Every file that the loader opens for curl, by a loader without settings. Nothing when one of them can't be told.
clean() { env -i PATH=/usr/bin:/bin "$@"; }
files() {
  clean ldd "$curl" | sed '/^[[:space:]]*linux-vdso/d; s/^[[:space:]]*//; s/^[^ ]* => //; s/ (0x[0-9a-f]*)$//' || return 1
  echo /etc/ld.so.cache
}
all() { [ "$(head -c 4 "$curl" | tail -c 3)" = ELF ] || return 1; echo "$(marks "$curl") $curl"; for l in $(files); do case $l in /*) echo "$(marks "$l") $l";; *) return 1;; esac; done; }
said=$(mktemp); trap 'rm -f "$said"' EXIT
# The marks are the same before and after, so the answer belongs to them.
if a=$(all 2>/dev/null) && { echo "$a"; echo; clean "$curl" -q --version; } > "$said" 2>/dev/null && [ "$(all 2>/dev/null)" = "$a" ]; then :; else : > "$said"; fi
# burl looks beside the path it was called by, which may be a link.
for f in "$b" "$(realpath "$b")"; do
  ln -sfn "$note" "$f.for"
  if [ -s "$said" ]; then rm -f "$f.version"; cp "$said" "$f.version"; chmod 644 "$f.version"; else rm -f "$f.version"; fi
  case $(stat -L -c %A "$(dirname "$f")") in ?????w*|????????w*) echo "Others may write to $(dirname "$f"), so burl won't trust the note there." ;; esac
done
