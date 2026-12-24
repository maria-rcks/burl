#!/bin/bash
# Writes static/order.txt: the functions that common calls run, in the order of their first use. Worth repeating
# after larger changes; names that no longer exist are passed over. The calls need no network.
# usage (root, throwaway container, after test/setup.sh and ./build.sh; needs qemu-user): order.sh
set -euo pipefail; cd "$(dirname "$0")/.."; w=$(mktemp -d); d=/tmp/burl-certs
trap 'kill $(jobs -p) 2>/dev/null; rm -rf "$w"' EXIT
cp out/curl "$w/keep"; SYMBOLS=1 ./build.sh; mv out/curl "$w/curl"; mv "$w/keep" out/curl; ./check-version.sh "$w/curl" > /dev/null
sh test/certs.sh "$d"; echo hello > "$w/small"; head -c 3000000 /dev/zero > "$w/big"
node test/h2server.js 23999 "$d/good.pem" "$d/good.key" & python3 -m http.server -d "$w" 23998 > /dev/null 2>&1 & sleep 2
i=10
run() { i=$((i+1)); qemu-x86_64 -cpu max -d in_asm -D "$w/log.$i" "$w/curl" "$@" > /dev/null 2>&1 || true; }
s=https://good.test:23999
run -s http://127.0.0.1:23998/small
run -s $s/
run -sSfL -o "$w/x" http://127.0.0.1:23998/big
run -sSfL -o "$w/x" $s/big
run -s --http1.1 -i -L -H 'Accept: a' -w '%{http_code}' $s/r
run -sS http://127.0.0.1:1/
run --version
run -s http://nosuch.invalid/
cat "$w"/log.* | sed -n 's/^IN: *//p' | sed '/^blood[$]/s/[$][^$]*$//' | awk 'NF && !seen[$0]++' > static/order.txt; wc -l static/order.txt
