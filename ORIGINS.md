# Origins

Every project whose source was opened to write burl, which files, and what for.

## curl 8.14.1

License: curl's own, in the style of MIT. burl reproduces its behaviour from this source, much of it function by function.

| Read | For |
|---|---|
| `src/tool_getparam.c`, `src/tool_paramhlp.c`, `src/tool_helpers.c`, `src/config2setopts.c`, `src/var.c` | options, their values and conflicts, `--variable` |
| `src/tool_parsecfg.c`, `src/tool_findfile.c` | `-K` and `.curlrc` |
| `src/tool_help.c`, `src/tool_listhelp.c` | `--help`, whose lines are curl's |
| `src/tool_operate.c`, `src/tool_operhlp.c`, `src/tool_urlglob.c` | transfers, file names, patterns, retries, exit codes |
| `src/tool_formparse.c`, `lib/mime.c` | `-F` |
| `src/tool_cb_wrt.c`, `src/tool_cb_hdr.c`, `src/tool_cb_dbg.c`, `src/tool_cb_prg.c`, `lib/progress.c` | writing bodies and headers, `-v` and `--trace`, progress |
| `src/tool_writeout.c` | `-w` |
| `src/tool_setopt.c`, `src/tool_easysrc.c`, `src/config2setopts.c` | `--libcurl` |
| `src/tool_msgs.c`, `src/tool_main.c` | warnings, SIGPIPE |
| `lib/http.c`, `lib/headers.c`, `lib/request.c`, `lib/sendf.c` | building requests, reading replies, redirects, limits |
| `lib/telnet.c` | `telnet://` |
| `lib/ftp.c`, `lib/pingpong.c` | `ftp://` and `ftps://` |
| `lib/http_digest.c`, `lib/vauth/digest.c`, `lib/netrc.c`, `lib/cookie.c` | logins and cookies |
| `lib/http_proxy.c`, `lib/cf-h1-proxy.c`, `lib/socks.c`, `lib/noproxy.c` | proxies |
| `lib/http_chunks.c`, `lib/content_encoding.c` | chunked and compressed bodies |
| `lib/url.c`, `lib/urlapi.c`, `lib/curlx/strparse.c`, `lib/parsedate.c`, `lib/file.c`, `lib/curl_range.c` | URLs, numbers, dates, `file://` |
| `lib/multi.c`, `lib/transfer.c`, `lib/cw-out.c`, `lib/connect.c`, `lib/hostip.c` | time limits, short replies, write errors, connections, `--resolve` |
| `lib/vtls/openssl.c` | TLS options, reading from a TLS connection and the words for its errors |

These were only searched for single lines, mostly error messages: `lib/http2.c`, `lib/cf-h2-proxy.c`, `lib/rtsp.c`, `lib/strerror.c`, `lib/http.h`, `lib/urldata.h`, `lib/ws.c` and the other files in `lib/vtls`.

Until December 2026 burl followed whichever curl was installed, from 8.5 to 8.24, and the same files of those versions were read where the programs differed. That code is gone.

curl's tests: the suite was run. Where burl failed, the command, and in some cases the reply and the expected result, of these tests in `tests/data` was read: 45, 178, 262, 391, 459, 747, 1028, 1056, 1067, 1154, 1159, 1417, 1436, 1457, 1468, 1470, 1489, 1493, 1634, and later of 60, 92, 98, 194, 319, 370, 378, 387, 393, 399, 418, 430 to 433, 436, 679, 748, 1040, 1122 to 1125, 1144, 1170, 1171, 1273, 1277, 1292, 1296, 1445, 1462, 1471, 1475, 1479, 1492 and 1633. No test of curl is in this repository. `test/suite.sh` downloads the suite.

How curl races IPv4 against IPv6 was written from general knowledge of curl and by comparing the two programs; of the code for it, in `lib/connect.c`, parts were read later, for its error messages and time limits.

For broken replies over HTTP/2, `lib/http2.c`, `Curl_retry_request` and `Curl_sendrecv` in `lib/transfer.c`, `Curl_http_done` in `lib/http.c` and the part of `lib/multi.c` that asks again were read later in full, and `src/tool_cb_hdr.c` for `%{num_headers}`.

## nghttp2 1.64.0

License: MIT. `src/frames.blood` judges what comes in over HTTP/2 in the order nghttp2 does, and reads packed headers with its limits. Read for that: the receiving half of `lib/nghttp2_session.c`, `lib/nghttp2_http.c`, the inflater and the static table in `lib/nghttp2_hd.c`, and the error texts in `lib/nghttp2_helper.c`.

## Blood 0.0.19 and 0.0.20

License: MIT. Read to use the language and its library, and as a pattern for the connection code in `src/conn.blood`: the guides in `docs/guide`, `skills/blood/SKILL.md`, parts of `std`, and in `pkg` the `http` package (above all `fetch.blood`, `h1/socket.blood` and `h2/*.blood`) and the `tls` package. Its SQLite package was read for another project. Nothing of that is here.

## TLS

License: Apache 2.0 or ISC, and older parts under the licenses of BoringSSL and OpenSSL. The files in `tls` and `static`, `src/awslc.blood` and the static link in `build.sh` come from [bh](https://github.com/maria-rcks/bh), a sister project under MIT, whose own ORIGINS.md says what was read for them. The words that burl prints for a broken TLS connection are OpenSSL's, taken from what curl prints.

## Name lookup

`src/names.blood` was written from RFC 1035 and 6724 and the manual pages of `nsswitch.conf`, `resolv.conf`, `hosts` and `gai.conf`. Where those leave something open, glibc's `getaddrinfo` was asked by running it, with `test/names.py`. The source of no resolver was opened.

## International host names

The Punycode in `src/url.blood` was written from RFC 3492 and checked against curl, which uses libidn2. The source of libidn2 was not opened.

## Not opened

No source of a C library, of wget, wget2, xh or any other HTTP client was opened. curl writes through the C library's stdio, and burl imitates its 4,096-byte blocks. That was written from general knowledge of how glibc's stdio behaves and checked by comparing results, without its source.

burl was written with an AI model, which also knows such projects from its training. What it wrote from there was checked against curl by running both.
