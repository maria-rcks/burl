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
- `ftp://` and `ftps://`: files, listings, uploads, folders, `-Q`, ranges, resuming, active and passive, `--ssl-reqd`
- `telnet://`, with `-t`, from standard input or `-T`
- `--libcurl`, which writes the same call as a C program
- `file://`, Unix sockets, `--resolve`, `--connect-to`, names with letters beyond ASCII

`out/curl --help all` lists the options.

## What it can't do

These end with a sentence that says so, before anything is sent. An option ends with exit code 2, a protocol with 1.

The numbers are the tests of curl's own suite that need it.

| Left out | Tests | What it would take |
|---|---|---|
| SMTP, IMAP, POP3 | 170 | a line protocol each, logins with SASL, and mail bodies: medium each |
| SFTP and SCP | 51 | SSH with its key exchange, ciphers and `known_hosts`: very large |
| NTLM | 37 | MD4, DES and three messages on one connection: medium |
| `ipfs://` and `ipns://` | 18 | rewriting the URL for a gateway: small |
| MQTT, TFTP | 35 | small to medium each |
| `--ftp-ssl-ccc` | 2 | going back to clear text on a connection: small. It ends with 4 where the server agrees |
| Gopher, DICT | 7 | small each |
| LDAP, RTSP, SMB, WebSocket | 0 | not counted, since the suite doesn't try them from the command line here |
| Kerberos (`--negotiate`) | 5 | the system's GSS-API, which a static program can't load. It stays out |
| `--http2` on a clear-text URL, which stays with HTTP/1.1 | 5 | the upgrade after the first reply: small to medium |
| A proxy reached over HTTPS, which ends with 4 | 3 | TLS within TLS: medium |
| `--hsts` and `--alt-svc` | 4 | a file each with its rules: small for the first, medium for the second |
| `--manual` | 1 | a text of its own |
| Saying in `-V` that it knows public suffixes (PSL) | 2 | nothing: it reads the list only where the system has one |
| HTTP/3, `--ech` | 0 | QUIC: very large. The suite can't try them here either |
| `--aws-sigv4`, DNS over HTTPS, `--dns-servers`, `--cert-status`, TLS-SRP, `--xattr`, `--mptcp`, `--ip-tos`, `--vlan-priority` | 0 | small to medium each |

`--help` lists only topics that burl has. `--engine` ends with 53, because there are none.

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
- `--interface` with the name of a host takes its address of the right kind, or ends with 45. curl takes the first one, or goes on without it.
- A Brotli reply is shown once it is complete, and one that breaks off is an error. Broken data is noticed before the end, but a page that sends its Brotli bit by bit shows nothing until then. Blood's package for it takes only whole replies; a decoder that goes on where it stopped would be medium.
- Without a list of public suffixes in `/usr/share/publicsuffix`, burl refuses cookies for single labels and for common second levels of countries, such as `co.uk`.
- The older ciphers with finite-field Diffie-Hellman aren't there.
- Over FTP, no command is sent with a line break or a zero byte in it, wherever that comes from: a path, a login or `-Q`. As with curl, an address in the server's answer to `PASV` isn't used unless `--no-ftp-skip-pasv-ip` asks for that, and names in listings are only printed.
- After `-T FILE -C -`, curl goes on with "one byte from the end" for the next address on the line, and gets only its last byte. burl gets it whole. A range too large to read ends with 33; curl gets nothing and ends with 0.
- Over TELNET, what the server says is shown at once. curl waits for the next line of input first. Where the server asks for a terminal type or a display that `-t` didn't give, curl crashes, and burl says nothing. A command right behind a carriage return is a command, not text. `-I` changes nothing.
- The words for a broken certificate can differ. The exit code doesn't.

## Tests

The tests run each call through curl 8.14.1 and burl and compare output, errors, exit code, files and what the server received. They need root in a throwaway container with Debian 13, because they add a test certificate and host names:

```sh
docker run --rm -it --privileged -v "$PWD:/burl" -w /burl debian:trixie sh -c 'test/setup.sh && test/run.sh'
```

| | same as curl |
|---|---|
| everyday calls, replies, redirects, retries, sending, cookies, proxies | 5,715 of 5,719 |
| certificates, TLS versions and HTTP/2 | 472 of 472 |
| what is left on disk: broken connections, links, permissions, two calls on one file | 735 of 735; small disks were made of tmpfs, and one setup whose disk fails while it's written to was not run |
| hosts with several addresses, up to 900 ms away, and names of this machine | 203 of 203 |
| floods of headers, trailers and redirects | 151 of 151 |
| pipes, signals, locales, and FTP and TELNET with made-up servers | 99 of 99 |
| exit codes where nothing but burl is there | 208 of 208 |
| random calls with secrets over redirects | 700 of 700 |
| broken replies over HTTP/2, 1,800 in clear text and 360 over TLS | 1,799 and 360 |
| random orders of options, and random odd replies | 2,494 of 2,496, and 4,992 of 4,992 |
| curl's own suite, `test/suite.sh`: 1,345 tests that start the command and that curl itself can run here | 991 pass with both, 5 only with curl |

The four are described [above](#where-it-differs-on-purpose), in [known faults](faults.md), or a matter of timing. The five of curl's suite are three for the manual and the help topics, one that sends a wrong `Content-Length`, and one with a range too large to read. 9 more fail with curl, too, and 340 need what the table [above](#what-it-cant-do) says is missing. Of all 1,839 tests 416 never start the command, but programs made from libcurl, or scripts.

`test/logins.py` also checks burl by itself: in no call did a login go further than the rules above allow, and 24 ways to smuggle in a header or a wrong length were refused. `test/names.py` compares the lookup of host names with glibc. `test/systems.sh` runs what needs no curl on seven Linux systems.
