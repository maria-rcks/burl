#!/bin/bash
# What happens where OpenSSL is missing, too old or broken: the original has to do the whole call, and nothing may
# be sent before. usage (root, throwaway container, after certs.sh): library.sh CANDIDATE
set -u; cand=$(realpath "$1"); w=$(mktemp -d); mkdir "$w"/{old,part,junk}; bad=0
printf '#!/bin/sh\necho original "$@"\n' > "$w/orig"; chmod +x "$w/orig"
names=$(sed -n '/^priv const NAMES/,/^]/p' "$(dirname "$0")/../src/openssl.blood" | sed -n 's/.*c"\(.*\)".*/\1/p' | grep -v '^OpenSSL_version')
{ for n in $names; do echo "int $n(void){return 0;}"; done; echo 'unsigned long OpenSSL_version_num(void){return 0x1010117fUL;} const char*OpenSSL_version(int t){return "1.1.1w";}'; } > "$w/old.c"
gcc -shared -fPIC -w -o "$w/old/libssl.so.3" "$w/old.c"; echo 'int SSL_new(void){return 0;}' > "$w/p.c"; gcc -shared -fPIC -w -o "$w/part/libssl.so.3" "$w/p.c"; echo junk > "$w/junk/libssl.so.3"
(cd "$w"; while :; do openssl s_server -accept 44331 -cert /tmp/burl-certs/good.pem -key /tmp/burl-certs/good.key -cert_chain /tmp/burl-certs/inter.crt -www -quiet >/dev/null 2>&1; done) & srv=$!
for i in $(seq 100); do (: < /dev/tcp/127.0.0.1/44331) 2>/dev/null && break; sleep .1; done
export BURL_ORIGINAL="$w/orig" HOME="$w"
check() { if [ "$2" = "$3" ]; then echo "same $1"; else echo "DIFF $1: $2, expected $3"; bad=1; fi; }
u=https://good.test:44331/
check 'a good library' "$("$cand" -s -o /dev/null -w '%{http_code}' $u)" 200
for d in old part; do check "library: $d" "$(LD_LIBRARY_PATH=$w/$d "$cand" -s $u)" "original -s $u"; check "library: $d, plain http" "$(LD_LIBRARY_PATH=$w/$d "$cand" -s -m 2 -w '%{http_code}' http://127.0.0.1:1/)" 000; done
check 'opened only for TLS' "$(strace -f -e trace=openat "$cand" -s -m 1 http://127.0.0.1:44331/ 2>&1 | grep -c 'lib\(ssl\|crypto\)')" 0
check 'opened for TLS' "$([ "$(strace -f -e trace=openat "$cand" -s -o /dev/null $u 2>&1 | grep -c 'libssl.so.3.*= [0-9]')" -ge 1 ] && echo yes)" yes
check 'starts no other program' "$(strace -f -e trace=execve,clone,clone3,fork,vfork "$cand" -s -o /dev/null -H 'Authorization: made-up' $u 2>&1 | grep -c '^execve\|clone\|fork')" 1
kill $srv; pkill -f 'accept 44331'; rm -rf "$w"; exit $bad
