# burl in detail

`curl` for everyday downloads, written in [Blood](https://blood-lang.org). It answers plain GET and HEAD calls itself, with the same output, files, errors and exit codes, and hands every other call to the original. It follows the version of curl it finds, from 8.5 to 8.24.

Early work: try it beside curl before you rely on it. It runs on Linux and is compared with the curl of Debian 13, Ubuntu 24.04 and 26.04, Fedora 42 and 43, Rocky Linux 10 and Arch. With a version it doesn't know, curl does every call: `curl --built-with` says so.

## How much faster

The [current results](numbers.md) compare burl with curl, wget, wget2, aria2 and Axel on one machine. The [earlier comparison with 17 alternatives](https://github.com/maria-rcks/burl/blob/8de15c6358187524d4015469bdd7ad055cd35f17/docs/numbers.md) includes bare hyper and reqwest clients, with one tie on delayed HTTP and one loss on disk size. The two runs used different hardware and builds.

[Known faults](faults.md)

## Build

Linux x86-64 needs [Blood](https://github.com/anomalyco/blood) 0.0.22, clang 16 or newer, lld, cmake, ninja, make and g++. The first build fetches and compiles the C and the TLS library, which takes about a minute. Two builds of the same source are the same file, if clang is the same.

```sh
./build.sh           # makes out/curl, one static file
out/curl --built-with # which curl is here, and does burl know it?
out/curl -fsSL https://example.com/
```

To use it, put it on your `PATH` under the name `curl`, before the original, which has to stay where it is: burl looks for it in `/usr/bin`, in Homebrew's folder and in `/bin`. Then run `./check-version.sh /path/to/the/new/curl`. It notes the version of the original beside burl, and what it answers to `--version`, which saves looking it up at every call. When curl is updated burl notices by itself.

## What it answers itself

GET and HEAD over HTTP/1.0, 1.1 and 2, in clear text or over TLS 1.2 and 1.3, when `-s` is given, with any of

- `-S -f -L -o -O -D -i -I -w -H -A -e -r -g -G -m -4 -N -q -X GET` and `-b name=value`
- `--retry` and its relatives, `--connect-timeout`, `--max-redirs`, `--fail-with-body`, `--http1.1`, `--path-as-is`, `--noproxy`, `--data-urlencode` with `-G`, `--resolve` with an IPv4 address, `--proto =https`

Use `--url-query` once or repeatedly with `value`, `=value` or `name=value`. For already encoded fields, use `--url-query '+a=b&c=one+two'`. Keep names to letters, digits and `-._~`. Raw values also accept `+` and percent escapes for non-control bytes. File forms and request bodies go to curl.

With curl 8.14.1, requests combining `-G`, `--url-query` and data options keep the URL’s existing query and append only the data fields in order. Curl ignores the `--url-query` fields when data is present. Burl handles `--data-urlencode` for GET and HEAD, or `--data-raw` for GET with the raw field syntax above. Mixing data options or using another curl version hands the combination to curl.

For stdout and `/dev/null`, `--no-progress-meter` also works in place of `-s`. It keeps errors visible. Retries and writes to named files still go to curl in this mode so it can print warnings.

TLS is [AWS-LC](https://github.com/aws/aws-lc), built into the program, with the certificates in `/etc/ssl/certs`. A security fix in AWS-LC needs a new build of burl, since updates of the system don't reach it: `tls/check.sh` tells when one is due.

## What it hands to the original

Everything else, as the same call with the same arguments: anything that sends data or uses another method, calls with a progress meter, proxies, `-u`, `-F`, `-T`, `-C`, `-k`, `-K`, `-v`, `--compressed`, `--create-dirs`, cookie files, netrc, several URLs, other protocols, and output to a terminal. Also a call that meets a bad certificate, an old cipher or a `.curlrc`, https where `openssl.cnf` forbids something that burl uses, which it doesn't on Debian, Ubuntu, Fedora and RHEL as they come, and host names that need more than `/etc/hosts` and DNS, such as `.local` ones, or on machines with settings for name lookup that burl doesn't know. systemd-resolved is asked over DNS.

`BURL_WHY=1` says why a call was handed over, or collects the reasons in a file when you give it a path. `BURL_ORIGINAL=/path` names the original, and `BLOOD_TOOLS_OFF=1` hands over everything.

### Without curl

With no identifiable curl installed, `-V` and `--version` report burl’s source identifier, the curl version it emulates, the linked AWS-LC version and the protocols and features it handles itself. A script found during the search for curl is not run just to identify the client. An explicitly selected `BURL_ORIGINAL` still takes precedence.

Where no curl is installed, burl acts as curl 8.16.0. A failed call ends with curl's exit code, and mostly in its words: 60 for a certificate that isn't trusted, 6 for an unknown name, 22 for `-f`, and so on. Calls without `-s` work too, without the progress meter. What only curl could do, such as sending data, ends with 127 and a sentence that says why.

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

`test/systems.sh` does that on all seven systems, each with its own curl. The counts are those on Debian 13; on the other six nothing differs either. `test/versions.sh` builds and compares versions that none of them has, and [docs/versions.md](versions.md) tells how burl learns a new one.

| | same as curl |
|---|---|
| calls, replies, redirects, retries and hosts that don't answer | 1,778 of 1,778, 74 of them asked twice, most with made-up redirects |
| certificates, TLS versions and HTTP/2 | 509 of 509 |
| what is left on disk: full disks, broken connections, links, permissions, two calls on one file | 495 of 495 |
| hosts with several addresses, up to 900 ms away, and names of this machine | 203 of 203 |
| pipes, signals, locales | 23 of 23 |
| exit codes where there is no curl, against those of curl 8.16.0 | 141 of 141 |
| host names, in 200 random setups of files, DNS and networks, against glibc | the same or left to curl |
| random broken replies | about 99%, 40% of them by asking twice, and no crash |
| curl's own suite, `test/suite.sh` | 1,505 of 1,556 pass; with curl itself 1,507 to 1,509 |

`test/version.py` checks that burl notices when curl changes. `test/names.py` compares the lookup of host names. It needs Blood in the container. `test/logins.py` plants a marker in every kind of login and watches the servers. In 5,000 calls it never left its host.

curl 8.14.0 and 8.14.1 as released exit with 0 when every retry failed. Debian fixed that in its 8.14.1, and burl follows the fix on purpose.

Two more known differences: on a full disk, the numbers in "passed N returned M" can be others, and errors about corrupt replies are sometimes worded differently. In curl's suite most calls use options that go to the original, so it says little about burl. The three tests that fail only with burl are redirects that are asked twice. A few others come and go with curl itself.
