#!/bin/bash
# burl is one file: it loads no library, starts no other program for a call it handles, and opens nothing of
# the system's OpenSSL unless it has to quote it. usage (root, throwaway container, after certs.sh): library.sh CANDIDATE
# The port lies below those that the system hands out to the other tests.
set -u; cand=$(realpath "$1"); w=$(mktemp -d); bad=0
(cd "$w"; while :; do openssl s_server -accept 14433 -cert /tmp/burl-certs/good.pem -key /tmp/burl-certs/good.key -cert_chain /tmp/burl-certs/inter.crt -www -quiet >/dev/null 2>&1; done) & srv=$!
for i in $(seq 100); do (: < /dev/tcp/127.0.0.1/14433) 2>/dev/null && break; sleep .1; done
# That took one turn of the server, which begins again for the next.
for i in $(seq 100); do curl -s -o /dev/null https://good.test:14433/ && break; sleep .1; done
export HOME="$w"
check() { if [ "$2" = "$3" ]; then echo "same $1"; else echo "DIFF $1: $2, expected $3"; bad=1; fi; }
u=https://good.test:14433/
check 'a call over TLS' "$("$cand" -s -o /dev/null -w '%{http_code}' $u)" 200
check 'needs no library' "$(readelf -d "$cand" | grep -c NEEDED)" 0
check 'opens no library' "$(strace -f -e trace=open,openat "$cand" -s -o /dev/null $u 2>&1 | grep -c '\.so')" 0
check 'starts no other program' "$(strace -f -e trace=execve,clone,clone3,fork,vfork "$cand" -s -o /dev/null -H 'Authorization: made-up' $u 2>&1 | grep -c '^execve\|clone\|fork')" 1
check 'reads one certificate, not all' "$(strace -f -e trace=open,openat "$cand" -s -o /dev/null $u 2>&1 | grep -c '/etc/ssl/certs/.*= [0-9]')" 1
check 'its addresses change' "$(readelf -h "$cand" | grep -c 'DYN')" 1
check 'its tables are read-only after the start' "$(readelf -l "$cand" | grep -c GNU_RELRO)" 1
kill $srv; pkill -f 'accept 14433'; rm -rf "$w"; exit $bad
