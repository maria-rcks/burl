#!/bin/sh
# Build burl. usage: build.sh           out/curl for this machine
#                    build.sh mac       on Linux: code for macOS on Apple silicon, in out/macos
#                    build.sh mac-link  on the Mac: out/curl from out/macos
# Needs Blood 0.0.19 and clang 16 or newer. The program stays on the system's C library, so that names
# resolve by the same rules as in the original.
set -eu
cd "$(dirname "$0")"; mkdir -p out
[ "${1:-}" = mac-link ] || blood pkg fetch >/dev/null   # a new clone has no copy of the http package yet
case "${1:-}" in
  "") blood build burl.main -o out/curl ;;
  mac) rm -rf out/macos; blood build burl.main --target macos-arm64 --emit ir -o out/macos ;;
  mac-link)
    o=$(mktemp -d); trap 'rm -rf "$o"' EXIT
    ls out/macos/*.ll | xargs -P 8 -I{} sh -c 'clang -O2 -mmacosx-version-min=15.0 -Wno-override-module -c "$1" -o "$2/$(basename "$1").o"' _ {} "$o"
    clang -mmacosx-version-min=15.0 -Wl,-dead_strip "$o"/*.o -o out/curl ;;
  *) echo "usage: build.sh [mac | mac-link]" >&2; exit 2 ;;
esac
