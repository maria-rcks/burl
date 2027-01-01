#!/bin/bash
# curl's own test suite, once with the original and once with a replacement. About two minutes with 4 processors.
# The suite belongs to curl and isn't part of this repository, so this fetches it.
# usage (root, throwaway container, after setup.sh): suite.sh CANDIDATE [WORKDIR] [NUMBERS...]
# Only the tests that start the command count; the others start small programs made from libcurl, or none. runtests asks
# `curl -V` what it may try, so what a replacement doesn't claim isn't run, and the table says how much that is.
set -u
version=8.14.1 sum=f4619a1e2474c4bbfedc88a7c2191209c8334b48fa1f4e53fd584cc12e9120dd
cand=$(realpath "$1"); work=$(realpath -m "${2:-/tmp/burl-suite}"); shift $(($# > 1 ? 2 : 1)); src=$work/curl-$version; mkdir -p "$work"; cd "$work" || exit 1
if [ ! -d "$src" ]; then
  curl -fsSLO "https://curl.se/download/curl-$version.tar.xz" && echo "$sum  curl-$version.tar.xz" | sha256sum -c --quiet || exit 1
  tar xJf "curl-$version.tar.xz"
fi
cd "$src" || exit 1
[ -f Makefile ] || ./configure --with-openssl --with-nghttp2 --with-zlib --without-libpsl --disable-ldap --quiet >"$work/configure.log" 2>&1
[ -f tests/server/sws ] || { make -j"$(nproc)" >"$work/make.log" 2>&1; make -C tests -j"$(nproc)" >>"$work/make.log" 2>&1; }
id tester >/dev/null 2>&1 || useradd -m tester
python3 - "$src/tests/data" > "$work/numbers" <<'P'
import glob, re, sys
for f in glob.glob(sys.argv[1] + '/test*'):
    n = re.fullmatch(r'.*/test(\d+)', f)
    if not n: continue
    t = open(f, encoding='latin1').read(); c = re.search(r'<command([^>]*)>', t)
    if c and 'type=' not in c[1] and '<tool>' not in t and not re.search(r'<keywords>.*^unittest$.*</keywords>', t, re.S | re.M): print(n[1])
P
parts=4
for who in orig new; do
  o=$work/$who; rm -rf "$o"; mkdir "$o"
  if [ $who = orig ]; then printf '#!/bin/bash\nexec /usr/bin/curl "$@"\n' > "$o/curl"; else
    cp "$cand" "$o/candidate"   # the suite runs as another user, who may not reach the clone
    # runtests wants a libcurl in the first line. A replacement that waits for ever would hold up all the rest.
    printf '#!/bin/bash\nif [ "$1" = -V ] || [ "$1" = --version ]; then "%s" -V | sed "1s|.*|curl %s (x86_64-pc-linux-gnu) libcurl/%s OpenSSL/3.5.4|"; exit; fi\nexec timeout -k 1 60 "%s" "$@"\n' "$o/candidate" $version $version "$o/candidate" > "$o/curl"
  fi
  chmod +x "$o/curl"
  sort -n "$work/numbers" | { if [ $# -gt 0 ]; then grep -xF "$(printf '%s\n' "$@")"; else cat; fi; } | awk -v o="$o" -v p=$parts '{ print > (o "/list" NR % p) }'
  for l in "$o"/list*; do
    p=$o/part${l##*list}; mkdir "$p"; for d in src lib docs scripts include; do ln -s "$src/$d" "$p/$d"; done; cp -r "$src/tests" "$p/tests"
    # Digest needs no NTLM, which is what runtests looks for, and the messages are those of a curl with its manual. All the numbers of skipped tests, please.
    sed -i 's/^\( *\)\$feature{"crypto"} = .*/\1$feature{"crypto"} = 1;/; s/^\( *\)\$feature{"manual"} = 0;/\1$feature{"manual"} = 1;/; s/my \$max = 9;/my $max = 99999;/' "$p/tests/runtests.pl"
  done
  chown -R tester "$o"
  for l in "$o"/list*; do
    p=$o/part${l##*list}; (cd "$p/tests" && su tester -c "LC_ALL=C.UTF-8 timeout 560 perl runtests.pl -a -n -k -j3 -c $o/curl $(tr '\n' ' ' < "$l")" > "$p.txt" 2>&1) &
  done; wait
done
# Some tests come and go when many run at once. What counts is what fails alone, too.
cat > "$work/table.py" <<'P'
import collections, glob, re, sys
work, alone = sys.argv[1], sys.argv[2:]
def read(who):
    ran, bad, skipped, done = set(), set(), {}, 0
    for f in glob.glob(f'{work}/{who}/part*.txt'):
        t = open(f, errors='replace').read(); done += 'TESTDONE' in t
        mine = {int(x) for x in open(f.replace('/part', '/list').replace('.txt', ''))}
        for why, which in re.findall(r'^TESTINFO: "(.*?)" \d+ times? \((.*?)\)', t, re.M): skipped.update({int(x): why for x in re.findall(r'\d+', which)})
        for which in re.findall(r'^TESTFAIL: These test cases failed: (.*)$', t, re.M): bad |= {int(x) for x in re.findall(r'\d+', which)}
        ran |= mine
    if done != len(glob.glob(f'{work}/{who}/list*')): sys.exit(f'the suite did not run to its end with {who}, see {work}/{who}/part*.txt')
    return ran - set(skipped), bad, skipped
(r1, b1, s1), (r2, b2, s2) = read('orig'), read('new')
if alone == ['ask']: print(*sorted(b2 - b1 - set(s1))); sys.exit()
b2 -= (b2 - b1) - {int(x) for x in alone}
row = lambda name, s: print(f'{len(s):5}  {name}')
row('tests that start the command', r1 | set(s1)); row('pass with both', (r1 - b1) & (r2 - b2)); row('fail only with the replacement: ' + ' '.join(map(str, sorted((r2 & b2) - b1))), (r2 & b2) - b1)
row('fail with both, or only with curl: ' + ' '.join(map(str, sorted(b1 & r2))), b1 & r2); row('not for the replacement, by what its -V says', (r1 & set(s2)))
for why, n in collections.Counter(s2[x] for x in r1 & set(s2)).most_common(): print(f'{n:13}  {why}')
row('not even for curl here', set(s1))
for why, n in collections.Counter(s1.values()).most_common(): print(f'{n:13}  {why}')
P
left=
for t in $(python3 "$work/table.py" "$work" ask); do
  p=$(ls -d "$work"/new/part*/ | head -1)
  for i in 1 2; do (cd "$p/tests" && su tester -c "LC_ALL=C.UTF-8 timeout 200 perl runtests.pl -a -n -k -c $work/new/curl $t" 2>&1) | grep -q '^TESTDONE: 1 tests out of 1 ' && continue 2; done
  left="$left $t"
done
python3 "$work/table.py" "$work" $left
