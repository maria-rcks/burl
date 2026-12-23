#!/bin/bash
# tls/check.sh : fails when a vulnerability is known in the AWS-LC that tls/build.sh names. Also says
# whether a newer release is out.
set -euo pipefail; cd "$(dirname "$0")"; eval "$(grep -E '^(VERSION|COMMIT)=' build.sh)"
at=https://github.com/aws/aws-lc; tags=$(git ls-remote --tags $at)
grep -qE "^$COMMIT	refs/tags/v$VERSION(\^\{\})?$" <<< "$tags" || { echo "v$VERSION isn't $COMMIT" >&2; exit 2; }
new=$(sed -nE 's#.*refs/tags/v([0-9]+\.[0-9]+\.[0-9]+)$#\1#p' <<< "$tags" | sort -V | tail -1)
[ "$new" = "$VERSION" ] || echo "AWS-LC $new is out, $VERSION is inside: $at/releases"
curl -fsS --retry 3 https://api.osv.dev/v1/query -d "{\"commit\":\"$COMMIT\"}" | python3 -c '
import json, sys
known = json.load(sys.stdin).get("vulns", [])
for v in known: print(v["id"], (v.get("summary") or v.get("details", ""))[:150], "https://osv.dev/" + v["id"])
print("%d known in AWS-LC %s" % (len(known), sys.argv[1])); sys.exit(bool(known))' "$VERSION"
