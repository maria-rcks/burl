# Numbers

<!-- count -->
Best in 13 of 19 tests, tied in 3, behind in 3.
<!-- end count --> The goal is to win every one.

<!-- table -->
| | burl | curl 8.14.1 | curl 8.24.0 | xh 0.26.3 | xh 0.24.0 | wget2 2.3.0 | wget2 2.2.0 | wget 1.25.0 | curlie 1.8.2 | HTTPie 3.2.4 | httpie-go 0.7.0 | aria2 1.37.0 | axel 2.17.14 | pget 0.2.1 | got 0.7.0 | hurl 8.1.0 | bare reqwest | bare hyper | against the best other |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| print the version | 3.8 ms | 3.6 ms | 2.1 ms | 0.7 ms | 1.3 ms | 1.2 ms | 6.0 ms | 1.2 ms | 0.8 ms | 105 ms | 1.2 ms | 4.0 ms | 0.9 ms |  |  | 3.5 ms |  |  | 5.8x slower than xh 0.26.3 |
| http, 6 bytes | 0.5 ms | 3.7 ms | 2.9 ms | 4.2 ms | 13.3 ms | 1.8 ms | 8.8 ms | 1.7 ms | 4.9 ms | 115 ms | 1.8 ms | 12.8 ms | 102 ms | 3.4 ms | 2.6 ms | 4.8 ms | 3.1 ms | 0.9 ms | **1.9x faster** than bare hyper |
| https, 6 bytes | 1.3 ms | 9.8 ms | 8.4 ms | 35.2 ms | 13.9 ms | 8.9 ms | 15.5 ms | 48.5 ms | 11.0 ms | 115 ms | 8.2 ms | 14.0 ms | 108 ms | 10.0 ms | 9.2 ms | 11.3 ms | 26.3 ms |  | **6.3x faster** than httpie-go 0.7.0 |
| http, 300 MB to a file | 47.1 ms | 150 ms | 146 ms | 117 ms | 76.3 ms | 84.7 ms | 93.0 ms | 101 ms | 147 ms | 426 ms | 155 ms | 456 ms | 244 ms | 166 ms | 315 ms | 379 ms | 54.1 ms | 50.4 ms | **1.1x faster** than bare hyper |
| http, 300 MB over an existing file | 86.3 ms | 352 ms | 369 ms | 249 ms | 123 ms | 99.2 ms | 112 ms | 287 ms | 357 ms | 288 ms | 335 ms | 453 ms | 255 ms | 169 ms | 298 ms | 477 ms | 112 ms | 220 ms | **1.1x faster** than wget2 2.3.0 |
| https, 300 MB to a file | 119 ms | 201 ms | 197 ms | 213 ms | 180 ms | 174 ms | 211 ms | 359 ms | 204 ms | 358 ms | 190 ms | 601 ms | 430 ms | 278 ms | 377 ms | 436 ms | 224 ms |  | **1.5x faster** than wget2 2.3.0 |
| https, 300 MB | 119 ms | 143 ms | 137 ms | 217 ms | 195 ms | 151 ms | 113 ms | 193 ms | 142 ms | 274 ms | 171 ms | 583 ms | 429 ms | 285 ms | 375 ms | 282 ms | 158 ms |  | 1.1x slower than wget2 2.2.0 |
| http, 6 bytes, 20 ms away | 40.7 ms | 44.6 ms | 43.5 ms | 44.7 ms | 53.5 ms | 42.4 ms | 49.2 ms | 42.1 ms | 45.8 ms | 152 ms | 42.3 ms | 53.6 ms | 142 ms | 84.6 ms | 83.7 ms | 45.3 ms | 43.5 ms | 41.2 ms | tied with bare hyper |
| https, 6 bytes, 20 ms away | 61.9 ms | 68.1 ms | 66.3 ms | 116 ms | 75.0 ms | 70.1 ms | 76.5 ms | 149 ms | 69.3 ms | 171 ms | 69.4 ms | 75.0 ms | 190 ms | 91.8 ms | 90.5 ms | 72.3 ms | 86.8 ms |  | **1.1x faster** than curl 8.24.0 |
| http, 100 KB to a file | 0.6 ms | 4.1 ms | 3.0 ms | 4.4 ms | 12.8 ms | 2.0 ms | 8.7 ms | 1.8 ms | 4.8 ms | 135 ms | 1.9 ms | 12.9 ms | 102 ms | 3.5 ms | 2.6 ms | 4.8 ms | 3.2 ms | 1.0 ms | **1.8x faster** than bare hyper |
| https, 5 MB to a file | 3.7 ms | 13.6 ms | 11.7 ms | 41.5 ms | 17.7 ms | 13.4 ms | 20.1 ms | 53.5 ms | 14.7 ms | 139 ms | 11.6 ms | 27.1 ms | 116 ms | 13.8 ms | 12.3 ms | 16.6 ms | 29.1 ms |  | **3.2x faster** than httpie-go 0.7.0 |
| https, 900 MB to a file | 353 ms | 562 ms | 552 ms | 497 ms | 441 ms | 478 ms | 573 ms | 947 ms | 562 ms | 1429 ms | 533 ms | 1816 ms | 1052 ms | 838 ms | 1322 ms | 1262 ms | 606 ms |  | **1.2x faster** than xh 0.24.0 |
| http, 900 MB | 124 ms | 137 ms | 142 ms | 308 ms | 131 ms | 144 ms | 147 ms | 184 ms | 140 ms | 257 ms | 165 ms | 1204 ms | 713 ms | 472 ms | 956 ms | 662 ms | 147 ms | 141 ms | **1.1x faster** than xh 0.24.0 |
| https, 300 MB, 2 processors | 120 ms | 139 ms | 134 ms | 216 ms | 190 ms | 150 ms | 119 ms | 199 ms | 141 ms | 271 ms | 161 ms | 565 ms | 436 ms | 263 ms | 356 ms | 282 ms | 156 ms |  | tied with wget2 2.2.0 |
| https, 5 MB, 20 ms away | 283 ms | 391 ms | 310 ms | 380 ms | 342 ms | 232 ms | 422 ms | 491 ms | 494 ms | 396 ms | 251 ms | 283 ms | 321 ms | 315 ms | 293 ms | 376 ms | 330 ms |  | tied with wget2 2.3.0 |
| memory, http, 6 bytes | 1.5 MB | 11.9 MB | 8.8 MB | 6.7 MB | 15.3 MB | 6.3 MB | 17.9 MB | 5.3 MB | 11.9 MB | 41.7 MB | 8.3 MB | 17.3 MB | 4.8 MB | 11.3 MB | 10.1 MB | 15.9 MB | 4.6 MB | 2.6 MB | **1.7x smaller** than bare hyper |
| memory, https, 6 bytes | 3.4 MB | 15.5 MB | 11.8 MB | 8.3 MB | 16.1 MB | 11.4 MB | 22.9 MB | 10.4 MB | 15.6 MB | 42.4 MB | 12.7 MB | 18.0 MB | 11.4 MB | 15.1 MB | 14.4 MB | 19.5 MB | 6.3 MB |  | **1.9x smaller** than bare reqwest |
| memory, https, 300 MB to a file | 4.4 MB | 15.6 MB | 11.9 MB | 10.2 MB | 16.4 MB | 21.3 MB | 32.1 MB | 10.4 MB | 15.6 MB | 46.6 MB | 16.6 MB | 33.3 MB | 27.9 MB | 16.2 MB | 22.9 MB | 619 MB | 6.8 MB |  | **1.5x smaller** than bare reqwest |
| size on disk, with its own libraries | 4.0 MB | 20.6 MB | 12.7 MB | 11.2 MB | 16.1 MB | 12.6 MB | 36.9 MB | 8.9 MB | 23.1 MB |  | 9.6 MB | 26.0 MB | 8.7 MB | 11.9 MB | 12.2 MB | 27.8 MB | 5.2 MB | 0.8 MB | 4.9x larger than bare hyper |
<!-- end table -->

Median times and median peak memory of 25 rounds. All programs fetch the same file from the same server and end with the same bytes, taking turns in random order. It's a tie when burl and the best other program are closer than the noise: what curl differs from itself in that test, and at least 5%.

## How each one ran

- Every program runs in its fastest mode that gives the same file. aria2, axel and got open 16 connections for files of 5 MB and more, pget the 4 it allows without asking. They need a server that can send parts of a file, and it sees many requests where burl sends one.
- A field is empty where a program can't do the test. "Bare hyper" speaks http only.
- xh and wget2 are here twice: the newest version, and the one Debian 13 has.
- burl answers `--version` with what curl said when `check-version.sh` ran, as long as curl and every library it loads are the same files. Otherwise curl answers.
- Two rows can't be won. 6 bytes from 20 ms away are two round trips for everybody, and a client that knows no TLS is smaller than the cryptography alone.
- Over an existing file, wget2 is fast for a reason burl won't copy: it opens the file twice, which gets around ext4's protection for files that are emptied and written again. A download that can vanish in a power cut isn't faster, it's broken.
- Size on disk counts a program and the libraries it loads, without the C library. Python's HTTPie isn't one file and has no size here.
- The tests with a round trip of 20 ms run over loopback with a delay and packets of 1,500 bytes.
- Of the six tests before the ones for memory only the one with 5 MB from 20 ms away was looked at while making burl faster.
- A call that is handed over at once costs about 0.3 to 1 ms more than calling curl. After a refused certificate it costs 5 to 8 ms more.

## The machine

A virtual machine with <!-- machine -->
16 processors of an AMD EPYC 4584PX 16-Core Processor, Linux 7.0.0-44-generic, Debian 13, 2026-12-23 16:33 UTC, burl at ff71b27. The noise was 5% or less, except in http, 6 bytes (14%), http, 100 KB to a file (7%), https, 5 MB, 20 ms away (26%).
<!-- end machine -->

The server is Apache on the same machine.

## Repeat it

In a throwaway container with Debian 13, as root, with burl built:

```sh
test/setup.sh && test/rivals.sh /tmp/rivals
python3 test/bench.py out/curl 25 --rivals /tmp/rivals --json first.json
python3 test/bench.py out/curl 25 --rivals /tmp/rivals --second --json second.json
python3 test/table.py first.json second.json   # writes the table here, and the picture and the count in the README
```

The results behind this page: [first set](numbers.json), [second set](numbers-second.json).
