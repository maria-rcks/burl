#!/bin/bash
# Every test but curl's own suite (suite.sh) and the benchmark (bench.py). About a minute with 8 processors.
# usage (root, throwaway container, after setup.sh): run.sh [CANDIDATE]
cd "$(dirname "$0")"; c=$(realpath "${1:-../out/curl}"); w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
sh certs.sh /tmp/burl-certs || exit 1
one() {
  local name=$1 o r t=$SECONDS; shift
  o=$("$@" 2>/dev/null); r=$?
  # Corrupt replies are worded differently now and then; there only a crash counts.
  [ $name != fuzz ] || { echo "$o" | tail -1 | grep -q ', 0 crashes'; r=$?; }
  { echo "== $name, $((SECONDS-t)) s"
    [ $r = 0 ] || { touch "$w/bad"; echo "FAILED, exit code $r"; echo "$o" | grep -A6 '^[0-9]* [0-9]*>[0-9]* \|^DIFF\|^CRASH\|^LOGIN\|^OTHER\|^EXIT\|^SHOWN\|^GOT\|^SILENT\|FAILED' | cut -c1-300 | head -40; }
    [ $name = library ] && echo "$o" || echo "$o" | tail -1; } > "$w/$name"
  cat "$w/$name"
}
# Two at a time: the first three keep many processors busy, the others mostly wait.
# In parts, because each leaves threads behind, and a container may allow too few for all of them.
{ for p in 1 2 3 4; do one compare-$p python3 compare.py "$c" --part $p/4; done; one tls python3 tls.py "$c"; one files python3 files.py "$c"; } &
{ one connect python3 connect.py "$c"; one edges python3 edges.py "$c"; one limits python3 limits.py "$c"; one replies python3 replies.py "$c" 20000; one options python3 options.py "$c" 8000; one alone python3 alone.py "$c"; one forms python3 forms.py "$c" 1000 $RANDOM; one library bash library.sh "$c"; one logins python3 logins.py "$c" 3000; one fuzz python3 fuzz.py "$c" 20; } &
wait
[ ! -e "$w/bad" ]
