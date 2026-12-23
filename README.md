<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="burl" height="56">
</picture>

`curl` for everyday downloads, written in [Blood](https://blood-lang.org). It answers plain GET and HEAD calls itself, with the same output, files, errors and exit codes as curl 8.14.1, and hands every other call to the original.

Early work: try it beside curl before you rely on it. It has been tested on Linux only.

## How much faster

<!-- picture -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Small file, http: burl 0.8 ms, bare hyper 1.0 ms, wget 1.7 ms, httpie-go 2.2 ms, wget2 2.4 ms, got 3.1 ms, curl 8.24 3.4 ms, curl 4.4 ms. Small file, https: burl 4.5 ms, curl 8.24 9.0 ms, httpie-go 9.3 ms, wget2 10.1 ms, got 10.5 ms, curl 10.6 ms, pget 11.4 ms, hurl 11.9 ms. 5 MB to disk, https: burl 25 ms, curl 8.24 41 ms, curl 41 ms, wget2 44 ms, curlie 53 ms, hurl 57 ms, bare reqwest 62 ms, httpie-go 70 ms. 300 MB to disk, http: burl 59 ms, bare hyper 63 ms, bare reqwest 70 ms, xh 93 ms, wget2 98 ms, wget 123 ms, curl 170 ms, curlie 171 ms. 300 MB, https: wget2 207 ms, curl 8.24 208 ms, curl 214 ms, curlie 218 ms, burl 219 ms, bare reqwest 252 ms, xh 301 ms, httpie-go 306 ms. Memory, https: bare reqwest 6.5 MB, xh 8.3 MB, burl 10.1 MB, wget 10.6 MB, wget2 11.6 MB, axel 11.7 MB, curl 8.24 12.2 MB, curl 16.2 MB." width="760">
</picture>

Best in 6 of 19 tests, tied in 5, behind in 8. It trails by 6 to 8% in four large downloads, by more in printing the version, which it leaves to curl, and in memory and size, because it loads all of OpenSSL. "Bare hyper" and "bare reqwest" are the smallest clients one can write on those two Rust libraries.
<!-- end picture -->

[All tests](docs/numbers.md)

## Build

Linux x86-64 needs [Blood](https://github.com/anomalyco/blood) 0.0.20, clang 16 or newer, lld, cmake, ninja, make and g++. The first build fetches and compiles the C and the TLS library, which takes about a minute. Two builds of the same source are the same file, if clang is the same.

```sh
./build.sh           # makes out/curl, one static file
./check-version.sh   # is the curl on this machine the version burl stands in for?
out/curl -fsSL https://example.com/
```

To use it, put it on your `PATH` under the name `curl`, before the original, which has to stay where it is: burl looks for it in `/usr/bin`, in Homebrew's folder and in `/bin`. After an update of curl, run `check-version.sh` again, because burl shows curl's version to servers.

## What it answers itself

GET and HEAD over HTTP/1.0, 1.1 and 2, in clear text or over TLS 1.2 and 1.3, when `-s` is given, with any of

- `-S -f -L -o -O -D -i -I -w -H -A -e -r -G -m -4 -N -q -X GET` and `-b name=value`
- `--retry` and its relatives, `--connect-timeout`, `--max-redirs`, `--fail-with-body`, `--http1.1`, `--path-as-is`, `--noproxy`, `--data-urlencode` with `-G`, `--resolve` with an IPv4 address, `--proto =https`

TLS is [AWS-LC](https://github.com/aws/aws-lc), built into the program, with the certificates in `/etc/ssl/certs`. A security fix in AWS-LC needs a new build of burl, since updates of the system don't reach it: `tls/check.sh` tells when one is due.

## What it hands to the original

Everything else, as the same call with the same arguments: anything that sends data or uses another method, calls without `-s`, proxies, `-u`, `-F`, `-T`, `-C`, `-k`, `-K`, `-v`, `--compressed`, `--create-dirs`, cookie files, netrc, several URLs, other protocols, and output to a terminal. Also a call that meets a bad certificate, an old cipher or a `.curlrc`, and host names that need more than `/etc/hosts` and DNS, such as `.local` ones, or on machines with settings for name lookup that burl doesn't know. systemd-resolved is asked over DNS.

`BURL_WHY=1` says why a call was handed over, or collects the reasons in a file when you give it a path. `BURL_ORIGINAL=/path` names the original, and `BLOOD_TOOLS_OFF=1` hands over everything.

### Asked twice

burl decides before it sends anything, wherever it can. Sometimes only the answer shows that a call belongs to the original: a redirect to another protocol, an odd address or a host with a bad certificate, or an HTTP/2 connection that breaks before the reply. Then the original starts over and the server sees the request twice. This happens only while nothing has been written, and burl can make no requests but GET and HEAD.

### Logins

A login goes only to the scheme, host and port it was typed for, over TLS or in clear text to this machine itself. What counts as a login is decided by a list of harmless headers: every other header is one. curl lets `-b` and most headers follow a redirect to another host. burl doesn't, and hands such a call to the original. A key in the path of a clear-text URL that looks like a file name isn't recognised.

A header on the command line can be seen in the process list while the call runs, as with curl.

## Tests

The tests run each call through curl and burl and compare output, errors, exit code, files and what the server received. They need root in a throwaway container, because they add a test certificate and host names:

```sh
docker run --rm -it --privileged -v "$PWD:/burl" -w /burl debian:trixie sh -c 'test/setup.sh && test/run.sh'
```

| | same as curl |
|---|---|
| calls, replies, redirects, retries and hosts that don't answer | 1,527 of 1,527, 14 of them asked twice |
| certificates, TLS versions and HTTP/2 | 321 of 321 |
| what is left on disk: full disks, broken connections, links, permissions, two calls on one file | 450 of 450 |
| hosts with several addresses, up to 900 ms away | 105 of 105 |
| pipes, signals, locales | 23 of 23 |
| host names, in 200 random setups of files, DNS and networks, against glibc | the same or left to curl |
| random broken replies | about 99%, 40% of them by asking twice, and no crash |
| curl's own suite, `test/suite.sh` | 1,505 of 1,556 pass; with curl itself 1,507 to 1,509 |

`test/names.py` compares the lookup of host names. It needs Blood in the container. `test/logins.py` plants a marker in every kind of login and watches the servers. In 5,000 calls it never left its host.

Two known differences: on a full disk, the numbers in "passed N returned M" can be others, and errors about corrupt replies are sometimes worded differently. In curl's suite most calls use options that go to the original, so it says little about burl. The three tests that fail only with burl are redirects that are asked twice. A few others come and go with curl itself.

## License

[MIT](LICENSE). burl follows curl's source closely; see [THIRD-PARTY.md](THIRD-PARTY.md) for its license and [ORIGINS.md](ORIGINS.md) for what was read.
