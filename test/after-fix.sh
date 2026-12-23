#!/bin/bash
# Everything worth running after a fix in one of the libraries inside: the build, all tests, host names, and curl's
# own suite. Leaves with 1 when something is really wrong. About six minutes with 8 processors.
# usage: after-fix.sh   in a throwaway container with Debian 13, as root and privileged, with Blood installed
set -uo pipefail; cd "$(dirname "$0")/.."; bad=0
test/setup.sh && ./build.sh || exit 1
test/run.sh || bad=1
python3 test/names.py 200 || bad=1
said=$(test/suite.sh out/curl) || bad=1; echo "$said" | tail -4
# These differ on purpose (1028, 1056 and 1159: redirects asked twice) or now and then with curl too (1468 and 1470).
for t in $(sed -n 's/^fail only with the replacement: //p' <<< "$said"); do
  case $t in 1028|1056|1159|1468|1470) ;; *) echo "FAILED: curl's test $t"; bad=1 ;; esac
done
grep -q '^fail only with the replacement' <<< "$said" || { echo "FAILED: curl's suite did not finish"; bad=1; }
[ $bad = 0 ] && echo "all fine"; exit $bad
