# Origins

Every project whose source was opened to write burl, which files, and what for.

## curl 8.14.1, and what changed between 8.5.0 and 8.24.0

License: curl's own, in the style of MIT. burl reproduces its behaviour from this source.

| Read | For |
|---|---|
| `src/tool_operate.c` | retries, empty output files, exit codes, `--fail-with-body` |
| `src/tool_cb_wrt.c`, `src/tool_cb_hdr.c` | writing the body and the headers |
| `src/tool_writeout.c` | `-w` |
| `src/tool_getparam.c` | `--data-urlencode`, which arguments curl hides |
| `src/tool_msgs.c`, `src/tool_main.c` | warnings under `-s`, SIGPIPE |
| `lib/http.c`, `lib/headers.c` | building requests, reading replies, redirects, which HTTP version to ask in |
| `lib/http_chunks.c`, `lib/content_encoding.c` | chunked bodies and Transfer-Encoding |
| `lib/urlapi.c`, `lib/curlx/strparse.c` | dot segments, encoding of redirects, numbers |
| `lib/multi.c`, `lib/transfer.c`, `lib/cw-out.c` | time limits, short replies, write errors |
| `lib/connect.c`, the end of the function that races addresses, and the lines in `lib/url.c` about protocols | the words for a refused connection and a refused protocol |
| `lib/vtls/openssl.c` | the function that reads from a TLS connection and words its errors |

These were only searched for single lines, mostly error messages: `lib/http2.c`, `lib/cf-h2-proxy.c`, `lib/request.c`, `lib/sendf.c`, `lib/hostip.c`, `lib/rtsp.c`, `lib/strerror.c`, `lib/http.h`, `lib/urldata.h`, `lib/ws.c` and the other files in `lib/vtls`.

For the other versions, the same files were read where the programs differed: `src/tool_operate.c`, `src/tool_getparam.c`, `src/tool_cb_hdr.c` and `src/tool_writeout.c`, and `lib/http.c`, `lib/http_chunks.c`, `lib/urlapi.c`, `lib/connect.c`, `lib/multi.c` and `lib/cf-ip-happy.c`, which came with 8.16. From 8.19 on also `lib/http2.c`, `lib/http_chunks.h`, `lib/cf-dns.c` and the reading part of `lib/vtls/openssl.c`. All files were searched for messages.

curl's tests: the suite was run. Where burl failed, the command, and in some cases the reply and the expected result, of these tests in `tests/data` was read: 45, 178, 262, 391, 459, 747, 1028, 1056, 1067, 1154, 1159, 1417, 1436, 1457, 1468, 1470, 1489, 1493, 1634. No test of curl is in this repository. `test/suite.sh` downloads the suite.

How curl raced IPv4 against IPv6 up to 8.15 was written from general knowledge of curl and by comparing the two programs; of the code for it, in `lib/connect.c`, parts were read later, for its error messages and time limits. The race since 8.16 follows `lib/cf-ip-happy.c`.

## Blood 0.0.19 and 0.0.20

License: MIT. Read to use the language and its library, and as a pattern for the connection code in `src/conn.blood`: the guides in `docs/guide`, `skills/blood/SKILL.md`, parts of `std`, and in `pkg` the `http` package (above all `fetch.blood`, `h1/socket.blood` and `h2/*.blood`) and the `tls` package. Its SQLite package was read for another project. Nothing of that is here.

## TLS

License: Apache 2.0 or ISC, and older parts under the licenses of BoringSSL and OpenSSL. The files in `tls` and `static`, `src/awslc.blood` and the static link in `build.sh` come from [bh](https://github.com/maria-rcks/bh), a sister project under MIT, whose own ORIGINS.md says what was read for them. The words that burl prints for a broken TLS connection are OpenSSL's, taken from what curl prints.

## Code from other projects of the same owner

`src/original.blood`, which starts the original, began as a copy of the same helper in the sister tool for `git`. The helper only calls `execv` and has nothing from git's source.

## OpenSSL's settings

`src/settings.blood` was written from the manual pages config(5) and SSL_CONF_cmd(3) and from the files that Debian, Ubuntu, Fedora and RHEL ship, and checked by comparing with curl. OpenSSL's source was not opened for it.

## Name lookup

`src/names.blood` was written from RFC 1035 and 6724 and the manual pages of `nsswitch.conf`, `resolv.conf`, `hosts` and `gai.conf`. Where those leave something open, glibc's `getaddrinfo` was asked by running it, with `test/names.py`. The source of no resolver was opened.

## nghttp2

License: MIT. The differences between 1.66.0 and 1.68.0 in `lib/nghttp2_session.c` were read, to learn since when a fault in one stream ends the whole connection.

## Not opened

No source of a C library, of wget, wget2, xh or any other HTTP client was opened. curl writes through the C library's stdio, and burl imitates its 4,096-byte blocks. That was written from general knowledge of how glibc's stdio behaves and checked by comparing results, without its source.

burl was written with an AI model, which also knows such projects from its training. What it wrote from there was checked against curl by running both.
