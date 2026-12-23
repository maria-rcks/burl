#!/bin/sh
# Is there a newer curl than burl follows? Says so in one line. Leaves with 0 when there is none, 1 when there is one
# and 2 when it couldn't find out. What to do then is in docs/versions.md. usage: newest-curl.sh
cd "$(dirname "$0")/.." || exit 2
ours=$(sed -n 's/^priv const VERSIONS.*"\([0-9.]*\)"\]$/\1/p' src/version.blood)
page=$(curl -fsSL -m 30 https://api.github.com/repos/curl/curl/releases/latest 2>/dev/null)
theirs=$(printf %s "$page" | sed -n 's/.*"tag_name": *"curl-\([0-9_]*\)".*/\1/p' | head -1 | tr _ .)
[ -n "$ours" ] && [ -n "$theirs" ] || { echo "couldn't find out which curl is the newest"; exit 2; }
[ "$(printf '%s\n' "$ours" "$theirs" | sort -V | tail -1)" = "$ours" ] && { echo "curl $theirs is the newest, and burl follows up to $ours"; exit 0; }
echo "curl $theirs is out, burl follows up to $ours: see docs/versions.md"; exit 1
