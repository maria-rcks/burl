#!/bin/bash
# curl's own test suite, once with the original and once with a replacement, through the same wrapper.
# The suite belongs to curl and isn't part of this repository, so this fetches it.
# usage (root, throwaway container): suite.sh CANDIDATE [WORKDIR]
# runtests adds tracing to every command, which only the original does. The wrapper takes that away and adds -s,
# so stderr and trace checks fail for both alike; what counts is the set of tests that pass for one and not the other.
set -u
version=8.14.1 sum=f4619a1e2474c4bbfedc88a7c2191209c8334b48fa1f4e53fd584cc12e9120dd
cand=$(realpath "$1"); work=$(realpath -m "${2:-/tmp/burl-suite}"); src=$work/curl-$version out=$work/out; mkdir -p "$out"; cd "$work"
if [ ! -d "$src" ]; then
  curl -fsSLO "https://curl.se/download/curl-$version.tar.xz" && echo "$sum  curl-$version.tar.xz" | sha256sum -c --quiet || exit 1
  tar xJf "curl-$version.tar.xz"
fi
cd "$src"
[ -f Makefile ] || ./configure --with-openssl --with-nghttp2 --with-zlib --without-libpsl --disable-ldap --quiet >"$out/configure.log" 2>&1
[ -f tests/server/sws ] || { make -j"$(nproc)" >"$out/make.log" 2>&1; make -C tests -j"$(nproc)" >>"$out/make.log" 2>&1; }
cp "$cand" "$out/candidate"   # the suite runs as another user, who may not reach the clone
for who in orig new; do
  [ $who = orig ] && bin=/usr/bin/curl || bin=$out/candidate
  cat > "$out/$who-curl" <<W
#!/bin/bash
a=(); while [ \$# -gt 0 ]; do case "\$1" in --trace-ascii|--trace-config) shift 2;; --trace-time|--verbose) shift;; *) a+=("\$1"); shift;; esac; done
case " \${a[*]} " in *" -V "*|*" --version "*|*" --help"*|*" -s"*) ;; *) a+=(-s);; esac
unset CURL_HOME SSL_CERT_FILE; export HOME=$out/home
[ $who = new ] && { echo x >> "$out/new-calls"; export BURL_WHY=$out/new-why; }
exec "$bin" "\${a[@]}"
W
  chmod +x "$out/$who-curl"
done
mkdir -p "$out/home"; rm -f "$out"/*.txt "$out"/*.fail; rm -f "$out"/new-why "$out"/new-calls; touch "$out"/new-why "$out"/new-calls
for who in orig new; do
  rm -rf "$out/t-$who"; cp -r tests "$out/t-$who"
done
id tester >/dev/null 2>&1 || useradd -m tester; chown -R tester "$work"
for who in orig new; do
  for d in src lib docs scripts; do ln -sfn "$src/$d" "$out/$d"; done
  (cd "$out/t-$who" && su tester -c "timeout 900 perl runtests.pl -a -n -k -j10 -c $out/$who-curl !flaky !unittest !libtest" > "$out/$who.txt" 2>&1) &
done; wait
for who in orig new; do grep -E '^TESTDONE.*OK' "$out/$who.txt" | sed "s/^/$who /"; grep ^TESTFAIL "$out/$who.txt" | grep -o '[0-9]\+' | sort -n > "$out/$who.fail"; done
for who in orig new; do grep -q "^TESTDONE.*OK" "$out/$who.txt" || { echo "the suite did not run with $who, see $out/$who.txt" >&2; exit 1; }; done
# Some tests come and go when ten run at once. What counts is what fails alone, too.
left=
for t in $(comm -13 <(sort "$out/orig.fail") <(sort "$out/new.fail")); do
  for i in 1 2 3; do (cd "$out/t-new" && su tester -c "timeout 300 perl runtests.pl -a -n -k -c $out/new-curl $t" 2>&1) | grep -q '^TESTDONE: 1 tests out of 1 ' && continue 2; done
  left="$left$t "
done
echo "fail only with the replacement: $left"
echo "calls: $(wc -l < "$out/new-calls"), to the original: $(wc -l < "$out/new-why")"
