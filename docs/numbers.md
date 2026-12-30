# Download benchmarks

These were measured with burl at 8de15c6. It handed what it couldn’t do to an installed curl and looked up that curl’s version at each call. Neither happens any more, so the rows about the version and the handoffs are history.

<!-- count -->
Best in 16 of 19 tests, tied in 1, behind in 2.
<!-- end count -->

<!-- table -->
| Test | burl | curl 8.5.0 | wget2 2.1.0 | wget 1.21.4 | aria2 1.37.0 | axel 2.17.13 | vs. best alternative |
|---|---|---|---|---|---|---|---|
| print the version | 5.0 ms | 4.7 ms | 3.1 ms | 1.6 ms | 4.5 ms | 1.1 ms | 351% more than axel 2.17.13 |
| http, 6 bytes | 0.66 ms | 4.4 ms | 4.0 ms | 2.1 ms | 12.7 ms | 102 ms | 68% less than wget 1.21.4 |
| https, 6 bytes | 2.1 ms | 23.4 ms | 12.1 ms | 19.0 ms | 13.9 ms | 119 ms | 83% less than wget2 2.1.0 |
| http, 300 MiB to a file | 114 ms | 112 ms | 85.0 ms | 101 ms | 240 ms | 288 ms | 34% more than wget2 2.1.0 |
| http, 300 MiB over an existing file | 80.7 ms | 177 ms | 106 ms | 164 ms | 260 ms |  | 24% less than wget2 2.1.0 |
| https, 300 MiB to a file | 116 ms | 206 ms | 216 ms | 239 ms | 392 ms | 759 ms | 44% less than curl 8.5.0 |
| https, 300 MiB | 129 ms | 205 ms | 155 ms | 285 ms | 434 ms | 939 ms | 17% less than wget2 2.1.0 |
| http, 6 bytes, 20 ms away | 41.2 ms | 45.9 ms | 45.2 ms | 42.9 ms | 52.4 ms | 143 ms | tied with wget 1.21.4 |
| https, 6 bytes, 20 ms away | 63.0 ms | 70.3 ms | 68.0 ms | 103 ms | 75.9 ms | 202 ms | 7% less than wget2 2.1.0 |
| http, 100 KB to a file | 0.80 ms | 4.6 ms | 4.2 ms | 2.0 ms | 11.4 ms | 102 ms | 60% less than wget 1.21.4 |
| https, 5 MB to a file | 5.9 ms | 31.1 ms | 19.0 ms | 25.5 ms | 28.2 ms | 357 ms | 69% less than wget2 2.1.0 |
| https, 900 MiB to a file | 421 ms | 649 ms | 732 ms | 799 ms | 1139 ms | 1544 ms | 35% less than curl 8.5.0 |
| http, 900 MiB | 158 ms | 196 ms | 211 ms | 204 ms | 650 ms | 795 ms | 19% less than curl 8.5.0 |
| https, 300 MiB, 2 processors | 134 ms | 188 ms | 157 ms | 298 ms | 380 ms | 835 ms | 15% less than wget2 2.1.0 |
| https, 5 MB, 20 ms away | 224 ms | 394 ms | 271 ms | 1440 ms | 284 ms | 594 ms | 17% less than wget2 2.1.0 |
| memory, http, 6 bytes | 1.7 MiB | 11.0 MiB | 8.3 MiB | 5.1 MiB | 17.9 MiB | 4.6 MiB | 63% less than axel 2.17.13 |
| memory, https, 6 bytes | 3.7 MiB | 13.7 MiB | 12.8 MiB | 9.5 MiB | 18.6 MiB | 9.7 MiB | 61% less than wget 1.21.4 |
| memory, https, 300 MiB to a file | 5.2 MiB | 23.4 MiB | 22.6 MiB | 9.5 MiB | 34.1 MiB | 43.3 MiB | 45% less than wget 1.21.4 |
| size on disk, with its own libraries | 4.3 MB | 18.0 MB | 17.5 MB | 9.2 MB | 55.7 MB | 6.1 MB | 29% less than axel 2.17.13 |
<!-- end table -->

The first 15 rows compare median wall time. The next three compare median peak resident memory. The final row compares the installed executable and its libraries. Each row compares burl to the best alternative that completed that test. Blank cells mean the client failed or could not run that case.

The harness shuffles the programs in each of 25 rounds after one warm-up. It runs curl twice per round. A time counts as tied if the relative gap is no larger than the gap between the two curl medians or 5%, whichever is greater. For memory and disk size the threshold is 5%. The startup control runs `/bin/true` and is excluded.

## What the numbers cover

- The server was Apache on loopback in a separate network namespace, with HTTP/2 and HTTP/1.1 enabled over TLS. The delayed tests added 10 ms each way with a 1,500-byte MTU. Server and output files were on a memory-backed ext4 filesystem.
- We measured burl built with Blood 0.0.22, clang 18.1.3, AWS-LC 5.19.0 and blibc. Its stripped static executable is 4,329,800 bytes. For dynamic programs, the disk row counts shared libraries once per program, excluding the loader, libc and libm. It excludes the system curl that burl still needs for handoffs.
- Large files contain 300 or 900 MiB. The JSON retains the older `MB` labels for those cases. The 100 KB and 5 MB cases use decimal units. Peak memory is in MiB, disk size in decimal MB.
- aria2 and Axel can use 16 connections for large files. When the destination is `/dev/null`, those two clients write a scratch file instead. Their output path adds work. Axel failed the overwrite test, so its cell is empty.
- The version check ran after installing the other clients had changed `/etc/ld.so.cache`. Burl correctly handed off to curl. After `./check-version.sh out/curl`, a separate 25-round check took 0.47 ms for burl and 4.41 ms for curl. The main table keeps the original 5.05 ms result.

In separate checks, all six programs produced byte-identical files for eight HTTP and HTTPS downloads each. Burl also matched the source when overwriting 300 MiB over HTTP and 5 MB over HTTPS. We checked `BURL_WHY=1` for those downloads, HEAD and HTTP 404. None needed curl. The timed runs check exit status and do not compare bytes on every iteration.

## Machine

<!-- machine -->
4 AMD EPYC vCPUs, Linux 7.0.0-44-generic, Ubuntu 24.04.4 LTS, 2026-12-26 04:22 UTC, burl at 8de15c6. The largest differences between curl medians were https, 6 bytes (8%), https, 5 MB to a file (6%), https, 5 MB, 20 ms away (11%).
<!-- end machine -->

[First set](numbers.json) · [Second set](numbers-second.json) · [Earlier run with 17 alternatives](https://github.com/maria-rcks/burl/blob/8de15c6358187524d4015469bdd7ad055cd35f17/docs/numbers.md)

## Curl-only run

On the same VM before the other packages were installed, burl finished ahead of Ubuntu curl 8.5.0 on all 15 times, three peak memory measurements and executable size. This run used a valid version cache. The other clients did not participate. [First set](curl-only.json) · [Second set](curl-only-second.json)

The following handoffs are outside both tables. Sending a local POST via `-X POST` took 3.13 ms through burl and 2.98 ms directly. When a certificate did not match the hostname, burl took 24.51 ms and curl took 20.69 ms. Both returned status 60.

## Follow-up on a stale loader cache

Burl now checks the last record written by `check-version.sh` first. When the loader cache changes, that skips 34 unnecessary file checks on the test machine. A cache hit still requires every record to match.

On one pinned Linux x86-64 core, we changed only the saved size of `/etc/ld.so.cache` in disposable version files. We timed `--version` through process exit and checked the output bytes and exit status every time. Two sets of 500 shuffled rounds each compared optimized builds against direct curl 8.14.1 after eight warm-ups. We reversed the cache conditions in the second set.

| Median wall time | Before (ded172e) | Loader record first | Direct curl |
|---|---:|---:|---:|
| Stale, first set | 13.82 ms | 13.51 ms | 12.73 ms |
| Stale, second set | 13.97 ms | 13.70 ms | 12.93 ms |
| Valid, first set | 1.23 ms | 1.22 ms | 12.38 ms |
| Valid, second set | 1.18 ms | 1.19 ms | 11.87 ms |

With stale records, the median paired savings were 0.37 ms and 0.39 ms (95% bootstrap intervals 0.23–0.46 and 0.27–0.47 ms). Both valid-cache intervals included zero. The stale result still includes starting curl and falls within the main table’s 5% tie threshold. Axel was unavailable for this follow-up.

## Repeat the comparison

Use an isolated, disposable VM. The test setup installs local certificate roots and names. The benchmark needs root, network namespaces, Apache with HTTP/2, a C compiler, iproute2 with netem, Python and space for the test data. See [setup.sh](../test/setup.sh) for the Debian dependencies. For the five alternatives above, install curl, wget, wget2, aria2 and axel. An empty rivals directory enables the clients installed on the system.

```sh
./build.sh
chmod 755 out
mkdir -p /tmp/rivals
uv run --no-project python test/bench.py out/curl 25 --rivals /tmp/rivals --json first.json
uv run --no-project python test/bench.py out/curl 25 --rivals /tmp/rivals --second --json second.json
uv run --no-project python test/table.py first.json second.json
```

Set `TMPDIR` to a memory-backed ext4 mount to reproduce the storage setup. To include more clients, build them with [rivals.sh](../test/rivals.sh) before running the two sets. The last command updates the table, README, JSON and both chart themes.
