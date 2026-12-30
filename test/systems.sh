#!/bin/bash
# What needs no curl to compare with, on the systems burl is meant for, in containers side by side: exit codes and
# messages, and that burl loads and starts nothing.
# usage (on a machine with docker, after build.sh): systems.sh [IMAGE...]
set -u; cd "$(dirname "$0")/.."; [ -x out/curl ] || { echo "build burl first" >&2; exit 2; }
[ $# -gt 0 ] || set -- debian:13 ubuntu:24.04 ubuntu:26.04 fedora:42 fedora:43 rockylinux/rockylinux:10 archlinux:latest
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT
# Older systems can't make some of the certificates.
docker run --rm --privileged -v "$PWD:/from:ro" -v "$w:/w" debian:13 bash -c 'apt-get update -qq; apt-get install -y -qq openssl ca-certificates >/dev/null 2>&1; sh /from/test/certs.sh /w/certs; chmod -R a+rX /w/certs' || exit 1
one() {
  o=$2/$(tr '/:' '__' <<< "$1"); docker run --rm --privileged -v "$PWD:/from:ro" -v "$2/certs:/certs:ro" "$1" bash -c 'cp -r /from /burl; cp -r /certs /tmp/burl-certs; cd /burl; rm -rf .blood work; test/setup.sh >/tmp/setup 2>&1 || { tail -5 /tmp/setup; exit 1; }; python3 test/alone.py out/curl && bash test/library.sh out/curl' > "$o" 2>&1; r=$?
  echo "=== $1, exit code $r"; grep -v '^same' "$o"; [ $r = 0 ] || touch "$2/bad"
}
export -f one; printf '%s\n' "$@" | xargs -P "${JOBS:-3}" -I{} bash -c 'one "$@"' _ {} "$w"
[ ! -e "$w/bad" ]
