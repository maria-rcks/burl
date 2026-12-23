#!/bin/sh
# What the tests need, on Debian 13. Run it as root in a throwaway container: the tests add a test certificate,
# host names and users. For example:
#   docker run --rm -it --privileged -v "$PWD:/burl" -w /burl debian:trixie sh -c 'test/setup.sh && test/run.sh'
set -eu
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl ca-certificates openssl python3 python3-h2 nodejs apache2 procps strace xxd gcc \
  iproute2 iptables wget wget2 xh stunnel4 make perl xz-utils autoconf automake libtool pkg-config libssl-dev clang lld cmake ninja-build musl-tools g++ zlib1g-dev libnghttp2-dev >/dev/null
