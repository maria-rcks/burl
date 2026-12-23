<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="burl" height="56">
</picture>

`curl` for everyday downloads, written in [Blood](https://blood-lang.org). It answers plain GET and HEAD calls itself, with the same output, files, errors and exit codes as curl 8.14.1, and hands every other call to the original.

Early work: try it beside curl before you rely on it. It has been tested on Linux only. The code compiles for macOS on Apple silicon, but nobody has run it there.

## Build

Linux x86-64 needs [Blood](https://github.com/anomalyco/blood) 0.0.19 and clang 16 or newer.

```sh
./build.sh           # makes out/curl
./check-version.sh   # is the curl on this machine the version burl stands in for?
out/curl -fsSL https://example.com/
```

To use it, put it on your `PATH` under the name `curl`, before the original, which has to stay where it is: burl looks for it in `/usr/bin`, in Homebrew's folder and in `/bin`. After an update of curl, run `check-version.sh` again, because burl shows curl's version to servers.

## What it answers itself

GET and HEAD over HTTP/1.0, 1.1 and 2, in clear text or over TLS 1.2 and 1.3, when `-s` is given, with any of

- `-S -f -L -o -O -D -i -I -w -H -A -e -r -G -m -4 -N -q -X GET` and `-b name=value`
- `--retry` and its relatives, `--connect-timeout`, `--max-redirs`, `--fail-with-body`, `--http1.1`, `--path-as-is`, `--noproxy`, `--data-urlencode` with `-G`, `--resolve` with an IPv4 address, `--proto =https`

TLS is the machine's OpenSSL 3, opened only when a call needs it, while the connection is being made.

## What it hands to the original

Everything else, as the same call with the same arguments: anything that sends data or uses another method, calls without `-s`, proxies, `-u`, `-F`, `-T`, `-C`, `-k`, `-K`, `-v`, `--compressed`, `--create-dirs`, cookie files, netrc, several URLs, other protocols, and output to a terminal. Also a call that meets a bad certificate, an old cipher, a `.curlrc`, or a machine without OpenSSL 3.

`BURL_WHY=1` says why a call was handed over, or collects the reasons in a file when you give it a path. `BURL_ORIGINAL=/path` names the original, and `BLOOD_TOOLS_OFF=1` hands over everything.

### Asked twice

burl decides before it sends anything, wherever it can. Sometimes only the answer shows that a call belongs to the original: a redirect to another protocol, an odd address or a host with a bad certificate, an HTTP/2 connection that breaks before the reply, or a retry that can't connect. Then the original starts over and the server sees the request twice. This happens only while nothing has been written, and burl can make no requests but GET and HEAD.

### Logins

A login goes only to the scheme, host and port it was typed for, over TLS or in clear text to this machine itself. What counts as a login is decided by a list of harmless headers: every other header is one. curl lets `-b` and most headers follow a redirect to another host. burl doesn't, and hands such a call to the original. A key in the path of a clear-text URL that looks like a file name isn't recognised.

A header on the command line can be seen in the process list while the call runs, as with curl.

## Numbers

Median time of 25 runs and peak memory. Programs took turns in random order. The best time in each row is bold.

| | curl 8.14.1 | burl | xh 0.24 | wget2 2.2 | wget 1.25 |
|---|---|---|---|---|---|
| http, 6 bytes | 5.9 ms | **1.2 ms** | 17.7 ms | 12.5 ms | 2.5 ms |
| https, 6 bytes | 13.4 ms | **6.7 ms** | 21.4 ms | 21.0 ms | 52.4 ms |
| http, 6 bytes, 20 ms away | 47.7 ms | **42.0 ms** | 59.5 ms | 53.0 ms | 43.7 ms |
| https, 6 bytes, 20 ms away | 75.1 ms | **66.7 ms** | 85.5 ms | 85.8 ms | 153.1 ms |
| http, 300 MB to a file | 298 ms | 152 ms | **141 ms** | **141 ms** | 231 ms |
| https, 300 MB | 133 ms | 138 ms | 182 ms | **124 ms** | 211 ms |
| memory, http | 12.2 MB | **2.6 MB** | 15.3 MB | 18.5 MB | 5.6 MB |
| memory, https | 15.9 MB | **9.6 MB** | 16.1 MB | 23.4 MB | 10.5 MB |

- Most of burl's lead is its start. On a real network the network takes most of the time, as in the rows with a round trip of 20 ms.
- Large downloads are where it loses. Another run moved those rows by up to 20%. In both, burl lost to `xh` and `wget2` when writing a file, and to `wget2` over TLS, where burl and curl are too close to tell apart.
- A call that is handed over at once costs about 0.3 to 1 ms more than calling curl. After a refused certificate it costs 5 to 8 ms more.

Measured with `test/bench.py` against Apache on the same machine: a virtual machine with 16 processors of an AMD Ryzen 9 9950X, Debian 13, all programs from Debian's packages. curl was measured twice in each run, and the two differed by up to 13%. [All results](docs/numbers.json).

## Tests

The tests run each call through curl and burl and compare output, errors, exit code, files and what the server received. They need root in a throwaway container, because they add a test certificate and host names:

```sh
docker run --rm -it --privileged -v "$PWD:/burl" -w /burl debian:trixie sh -c 'test/setup.sh && test/run.sh'
```

| | same as curl |
|---|---|
| calls, replies, redirects and retries | 1,207 of 1,207, 12 of them asked twice |
| certificates, TLS versions and HTTP/2 | 288 of 288 |
| what is left on disk: full disks, broken connections, links, permissions, two calls on one file | 377 of 377 |
| hosts with several addresses, up to 900 ms away | 105 of 105 |
| pipes, signals, locales | 23 of 23 |
| random broken replies | about 99%, 40% of them by asking twice, and no crash |
| curl's own suite, `test/suite.sh` | 1,505 of 1,556 pass; with curl itself 1,507 to 1,509 |

`test/logins.py` plants a marker in every kind of login and watches the servers. In 5,000 calls it never left its host.

Two known differences: on a full disk, the numbers in "passed N returned M" can be others, and errors about corrupt replies are sometimes worded differently. In curl's suite most calls use options that go to the original, so it says little about burl. The three tests that fail only with burl are redirects that are asked twice. A few others come and go with curl itself.

## License

[MIT](LICENSE). burl follows curl's source closely; see [THIRD-PARTY.md](THIRD-PARTY.md) for its license and [ORIGINS.md](ORIGINS.md) for what was read.
