# Following a new version of curl

curl comes out about every two months, and some of what it says or does changes each time. burl follows the curl that is installed, so each version needs to be compared once. A version burl doesn't know is safe: curl then does every call itself. Comparing takes a few minutes; what takes time is a version that changed something.

`test/newest-curl.sh` tells whether there is a newer one.

## Steps

1. Add the version at the end of `VERSIONS` in `src/version.blood`, whose type says how many there are, build, and run `test/versions.sh 8.25.0` in a throwaway container. It builds that curl and compares calls, connections, TLS, files and pipes. For a version that changes nothing this is all.
2. Group what differs. Hundreds of differences are mostly a handful of rules: 8.21 had 123, and four rules explained them.
3. For each rule find the line in curl's source, and since when it is there. Differences in messages show up fastest by comparing all `failf(`, `errorf(` and `warnf(` strings of the two sources, which also finds those no test has met. Write a test for them first.
4. Write the rule where the behaviour is, as `curl.since(82500)`, with a comment that says what changed. Never copy the version into a table of its own, and don't change what older versions get.
5. Run `test/versions.sh` for the new version and for a few old ones, and `test/systems.sh` for the systems that people have. What a distribution patches only shows there.
6. Note in `ORIGINS.md` which files of curl were read.

## What to watch for

- **It isn't only curl.** Some behaviour comes from the libraries that curl uses: how a cut TLS connection ends (OpenSSL 3.2), or whether a fault in one HTTP/2 stream ends the connection (nghttp2 1.67). A curl built on Debian doesn't show what Fedora's does.
- **Distributions patch.** Debian's 8.14.1 has a fix that the released 8.14.1 lacks. Where the two differ burl follows the fix.
- **A tie.** Some differences are one millisecond wide, such as a wait that ends exactly at a limit. Look at the source before writing a rule for those.
- **An empty test.** When burl hands everything to curl, everything is the same. The tests therefore count what burl did itself and fail below a floor.

## Where burl differs on purpose

- When every retry failed, curl 8.14.0 and 8.14.1 as released exit with 0. burl exits with the error, as Debian's does.
- Since 8.20 curl asks for IPv4 and IPv6 addresses separately. A name that `/etc/hosts` has with an IPv4 address only is then also looked up in DNS, and if that knows an IPv6 address the call goes there. burl stays with the hosts file: what is meant for this machine stays on it.
- Where no curl is installed burl acts as 8.16.0, the newest version whose replies it can all handle by itself.
