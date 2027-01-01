#!/bin/sh
# What the tests need, on Debian 13. Run it as root in a throwaway container: the tests add a test certificate,
# host names and users. For example:
#   docker run --rm -it --privileged -v "$PWD:/burl" -w /burl debian:trixie sh -c 'test/setup.sh && test/run.sh'
set -eu
if command -v dnf >/dev/null; then  # Fedora and RHEL, for the comparison with their curl; burl is built on Debian
  # RHEL and its rebuilds keep glibc-static in a repository that is off at first.
  crb=; ! dnf repolist --all 2>/dev/null | grep -q '^crb ' || crb=--enablerepo=crb
  dnf install -y -q $crb curl python3 python3-pip nodejs openssl procps-ng strace gcc glibc-static jq iproute iproute-tc iptables-nft e2fsprogs xfsprogs dosfstools quota diffutils util-linux >/dev/null
  dnf install -y -q util-linux-script >/dev/null 2>&1 || true
  python3 -c 'import hpack' 2>/dev/null || pip3 install -q --root-user-action=ignore h2 >/dev/null; exit 0
fi
if command -v pacman >/dev/null; then  # Arch
  pacman -Syu --noconfirm --needed curl python python-h2 nodejs openssl procps-ng strace gcc musl jq iproute2 iptables jq e2fsprogs xfsprogs dosfstools quota-tools diffutils util-linux which >/dev/null; exit 0
fi
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git curl ca-certificates openssl python3 python3-h2 nodejs apache2 procps strace xxd gcc \
  iproute2 iptables jq e2fsprogs xfsprogs btrfs-progs dosfstools quota wget stunnel4 make perl xz-utils autoconf automake libtool pkg-config libssl-dev clang lld cmake ninja-build g++ zlib1g-dev libnghttp2-dev nghttp2-proxy openssh-server >/dev/null
# For bench.py only, and not in every system.
apt-get install -y -qq wget2 xh >/dev/null 2>&1 || true
