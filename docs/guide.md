# burl in detail

`curl` for HTTP and HTTPS, written in [Blood](https://blood-lang.org). It takes the options of curl 8.14.1 and answers with the same output, files, errors and exit codes. No other curl is needed, and burl never starts one: it behaves the same with or without one on the machine.

Early work: try it on your own calls before you rely on it. It runs on Linux and is compared with the curl 8.14.1 of Debian 13.

## How much faster

The [last full comparison](numbers.md) with curl, wget, wget2, aria2 and Axel was made with an earlier version, which sent no data. The [comparison with 17 alternatives](https://github.com/maria-rcks/burl/blob/8de15c6358187524d4015469bdd7ad055cd35f17/docs/numbers.md) is older still.

[Known faults](faults.md)

## Build

Linux x86-64 needs [Blood](https://github.com/anomalyco/blood) 0.0.30, clang 16 or newer, lld, cmake, ninja, make and g++. The first build fetches and compiles the C and the TLS library, which takes about a minute. Two builds of the same source are the same file, if clang is the same.

```sh
./build.sh           # makes out/curl, one static file
out/curl -fsSL https://example.com/
```

To use it, put it on your `PATH` under the name `curl`. The certificates it trusts are those of the system, in `/etc/ssl/certs`, unless `--cacert`, `--capath`, `CURL_CA_BUNDLE`, `SSL_CERT_FILE` or `SSL_CERT_DIR` name others.

TLS is [AWS-LC](https://github.com/aws/aws-lc), built into the program. A security fix there needs a new build of burl, since updates of the system don't reach it: `tls/check.sh` tells when one is due.

## What it does

- Every method and body: `-X`, `-d` and its relatives, `--json`, `-F`, `-T`, with files, standard input, chunks and `Expect: 100-continue`
- Redirects, and which method and body survive them
- Logins with Basic, Digest and Bearer, from `-u`, URLs and `.netrc`, and client certificates
- Cookies from `-b` and `-c`, in curl's file format
- HTTP/1.0, 1.1 and 2, TLS 1.2 and 1.3, older TLS where it is asked for, `-k`, pinned keys
- Proxies: HTTP, tunnels, SOCKS 4 and 5, from `-x` and the usual variables
- `--compressed` with gzip, deflate, Brotli and zstd
- `-o`, `-O`, `-J`, `-C`, `-r`, `-z`, `-D`, `-w`, `--retry`, several URLs, `--next`, URL patterns, `.curlrc`, `-v` and `--trace`
- `file://`, Unix sockets, `--resolve`, `--connect-to`, names with letters beyond ASCII

`out/curl --help all` lists the options.

## What it can't do

These end with a sentence that says so, before anything is sent. An option ends with exit code 2, a protocol with 1.

- FTP, SFTP, SCP, SMTP, IMAP, POP3, LDAP, TELNET, TFTP, MQTT, RTSP, SMB, WebSocket, Gopher and DICT
- NTLM and Kerberos (`--negotiate`), and a proxy reached over HTTPS, which ends with 4
- HTTP/3, `--aws-sigv4`, DNS over HTTPS and `--dns-servers`, `--hsts`, `--alt-svc`, `--ech`, `--cert-status`, `--crlfile`, TLS-SRP, `--libcurl`, `--xattr`, `--mptcp`, `--ip-tos` and `--vlan-priority`

`--manual` has nothing to show.

## Where secrets go

What burl sends after a redirect to another host, port or scheme follows curl:

- `-u`, `--oauth2-bearer`, `-H 'Authorization: …'` and `-H 'Cookie: …'` go only to the host, port and scheme of the first URL, unless `--location-trusted` says otherwise. A login in a URL counts for that URL.
- **Everything else goes along.** That includes a key in a header of its own, such as `X-Api-Key`, and cookies given as `-b 's=x'`. curl 8.14.1 does the same. Leave out `-L` for such calls, or put the cookie in a file, where it belongs to a host.
- Cookies from a file or a server go where their domain, path and `Secure` allow. `.netrc` gives each host its own login.

Certificates and host names are checked unless `-k` is given. A login on the command line can be seen in the process list while the call runs, as with curl.

## Where it differs on purpose

- A line break or a zero byte in a header, a cookie, the user agent, the referrer, the method or the range ends the call with 43. curl sends some of them, which lets text from elsewhere add headers of its own.
- So does a `Content-Length` that isn't the length of the body, or that stands beside chunks.
- `%{url_effective}` doesn't show the login of `-u`, which curl puts there after a redirect.
- `-Z` runs one transfer after another.
- When every retry failed, curl 8.14.1 as released exits with 0. burl exits with the error, as Debian's does.
- Over HTTP/2, a header whose name isn't allowed there is left out.
- `--http2` on a clear-text URL stays with HTTP/1.1. `--http2-prior-knowledge` works.
- A Brotli reply is shown once it is complete, and one that breaks off is an error.
- Without a list of public suffixes in `/usr/share/publicsuffix`, burl refuses cookies for single labels and for common second levels of countries, such as `co.uk`.
- The older ciphers with finite-field Diffie-Hellman aren't there.
- The words for a broken certificate can differ. The exit code doesn't.

## Tests

The tests run each call through curl 8.14.1 and burl and compare output, errors, exit code, files and what the server received. They need root in a throwaway container with Debian 13, because they add a test certificate and host names:

```sh
docker run --rm -it --privileged -v "$PWD:/burl" -w /burl debian:trixie sh -c 'test/setup.sh && test/run.sh'
```

| | same as curl |
|---|---|
| everyday calls, replies, redirects, retries, sending, cookies, proxies | 5,679 of 5,687 |
| certificates, TLS versions and HTTP/2 | 466 of 466 |
| what is left on disk: broken connections, links, permissions, two calls on one file | 735 of 735; small disks were made of tmpfs, and one setup whose disk fails while it's written to was not run |
| hosts with several addresses, up to 900 ms away, and names of this machine | 203 of 203 |
| floods of headers, trailers and redirects | 151 of 151 |
| pipes, signals, locales | 23 of 23 |
| exit codes where nothing but burl is there | 212 of 212 |
| random calls with secrets over redirects | 700 of 700 |
| broken replies over HTTP/2, 1,800 in clear text and 360 over TLS | 1,799 and 360 |
| random orders of options, and random odd replies | 2,494 of 2,496, and 4,992 of 4,992 |
| curl's own suite, `test/suite.sh` | 511 of 534 pass; with curl itself 522 |

The eight are described [above](#where-it-differs-on-purpose), in [known faults](faults.md), or a matter of timing. Of the tests in curl's suite that pass only with curl, seven expect a curl without its manual, one a wrong `Content-Length`, two an error without a progress meter, and one curl's list of help topics.

`test/logins.py` also checks burl by itself: in no call did a login go further than the rules above allow, and 24 ways to smuggle in a header or a wrong length were refused. `test/names.py` compares the lookup of host names with glibc. `test/systems.sh` runs what needs no curl on seven Linux systems.
