# Numbers

<!-- count -->
Best in 17 of 19 tests, tied in 1, behind in 1.
<!-- end count --> The goal is to win every one.

<!-- table -->
| | burl | curl 8.14.1 | curl 8.24.0 | xh 0.26.3 | xh 0.24.0 | wget2 2.3.0 | wget2 2.2.0 | wget 1.25.0 | curlie 1.8.2 | HTTPie 3.2.4 | httpie-go 0.7.0 | aria2 1.37.0 | axel 2.17.14 | pget 0.2.1 | got 0.7.0 | hurl 8.1.0 | bare reqwest | bare hyper | against the best other |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| print the version | 1.6 ms | 16.3 ms | 10.3 ms | 1.8 ms | 6.7 ms | 7.5 ms | 20.6 ms | 6.3 ms | 8.7 ms | 337 ms | 7.2 ms | 15.1 ms | 4.6 ms |  |  | 14.1 ms |  |  | **1.1x faster** than xh 0.26.3 |
| http, 6 bytes | 3.7 ms | 15.6 ms | 13.6 ms | 16.7 ms | 46.3 ms | 8.7 ms | 27.3 ms | 8.6 ms | 21.9 ms | 335 ms | 9.2 ms | 42.4 ms | 107 ms | 17.7 ms | 14.5 ms | 15.5 ms | 13.3 ms | 6.0 ms | **1.6x faster** than bare hyper |
| https, 6 bytes | 7.2 ms | 31.8 ms | 28.9 ms | 54.3 ms | 45.2 ms | 30.4 ms | 39.6 ms | 64.4 ms | 46.8 ms | 349 ms | 37.3 ms | 40.3 ms | 123 ms | 52.9 ms | 43.6 ms | 38.6 ms | 49.6 ms |  | **4.0x faster** than curl 8.24.0 |
| http, 300 MB to a file | 71.4 ms | 161 ms | 147 ms | 186 ms | 115 ms | 107 ms | 131 ms | 125 ms | 161 ms | 517 ms | 243 ms | 368 ms | 378 ms | 213 ms | 250 ms | 405 ms | 88.8 ms | 83.4 ms | **1.2x faster** than bare hyper |
| http, 300 MB over an existing file | 98.5 ms | 231 ms | 220 ms | 258 ms | 183 ms | 146 ms | 146 ms | 187 ms | 240 ms | 526 ms | 287 ms | 368 ms | 354 ms | 201 ms | 222 ms | 445 ms | 143 ms | 150 ms | **1.5x faster** than bare reqwest |
| https, 300 MB to a file | 161 ms | 251 ms | 223 ms | 318 ms | 289 ms | 227 ms | 290 ms | 396 ms | 233 ms | 668 ms | 388 ms | 582 ms | 470 ms | 438 ms | 492 ms | 536 ms | 289 ms |  | **1.4x faster** than curl 8.24.0 |
| https, 300 MB | 180 ms | 220 ms | 207 ms | 431 ms | 344 ms | 232 ms | 228 ms | 303 ms | 215 ms | 575 ms | 444 ms | 679 ms | 500 ms | 574 ms | 668 ms | 393 ms | 291 ms |  | **1.1x faster** than curl 8.24.0 |
| http, 6 bytes, 20 ms away | 42.4 ms | 52.3 ms | 49.6 ms | 51.9 ms | 75.7 ms | 46.2 ms | 60.5 ms | 44.7 ms | 57.3 ms | 356 ms | 47.1 ms | 71.4 ms | 146 ms | 93.3 ms | 91.8 ms | 52.7 ms | 49.3 ms | 44.0 ms | tied with bare hyper |
| https, 6 bytes, 20 ms away | 64.1 ms | 75.2 ms | 72.3 ms | 122 ms | 88.5 ms | 79.4 ms | 87.1 ms | 155 ms | 77.8 ms | 303 ms | 78.2 ms | 83.5 ms | 199 ms | 103 ms | 99.6 ms | 83.4 ms | 96.9 ms |  | **1.1x faster** than curl 8.24.0 |
| http, 100 KB to a file | 1.3 ms | 6.5 ms | 5.8 ms | 7.3 ms | 22.0 ms | 3.9 ms | 13.8 ms | 3.4 ms | 8.7 ms | 229 ms | 3.6 ms | 17.4 ms | 104 ms | 5.9 ms | 4.7 ms | 8.1 ms | 6.1 ms | 2.0 ms | **1.6x faster** than bare hyper |
| https, 5 MB to a file | 5.9 ms | 21.2 ms | 16.9 ms | 44.9 ms | 32.1 ms | 20.7 ms | 31.3 ms | 58.3 ms | 23.1 ms | 243 ms | 20.4 ms | 34.1 ms | 125 ms | 21.6 ms | 20.9 ms | 28.5 ms | 33.8 ms |  | **2.9x faster** than curl 8.24.0 |
| https, 900 MB to a file | 374 ms | 454 ms | 424 ms | 551 ms | 612 ms | 426 ms | 553 ms | 770 ms | 464 ms | 916 ms | 710 ms | 1087 ms | 774 ms | 850 ms | 671 ms | 1138 ms | 541 ms |  | **1.1x faster** than curl 8.24.0 |
| http, 900 MB | 134 ms | 175 ms | 203 ms | 402 ms | 191 ms | 200 ms | 193 ms | 164 ms | 205 ms | 385 ms | 199 ms | 692 ms | 630 ms | 457 ms | 495 ms | 762 ms | 165 ms | 201 ms | **1.2x faster** than wget 1.25.0 |
| https, 300 MB, 2 processors | 124 ms | 163 ms | 162 ms | 231 ms | 234 ms | 158 ms | 133 ms | 225 ms | 151 ms | 340 ms | 195 ms | 396 ms | 344 ms | 283 ms | 257 ms | 276 ms | 182 ms |  | **1.1x faster** than wget2 2.2.0 |
| https, 5 MB, 20 ms away | 225 ms | 301 ms | 479 ms | 379 ms | 354 ms | 242 ms | 322 ms | 806 ms | 301 ms | 475 ms | 257 ms | 291 ms | 325 ms | 323 ms | 300 ms | 305 ms | 311 ms |  | **1.1x faster** than wget2 2.3.0 |
| memory, http, 6 bytes | 0.9 MB | 12.3 MB | 8.9 MB | 6.7 MB | 15.5 MB | 6.5 MB | 18.5 MB | 5.5 MB | 12.2 MB | 41.9 MB | 8.3 MB | 17.9 MB | 4.8 MB | 11.2 MB | 10.0 MB | 16.6 MB | 4.9 MB | 2.6 MB | **2.9x smaller** than bare hyper |
| memory, https, 6 bytes | 2.6 MB | 16.0 MB | 12.0 MB | 8.3 MB | 16.4 MB | 11.5 MB | 23.7 MB | 10.8 MB | 16.0 MB | 42.6 MB | 12.9 MB | 18.6 MB | 11.5 MB | 15.3 MB | 14.7 MB | 20.5 MB | 6.7 MB |  | **2.6x smaller** than bare reqwest |
| memory, https, 300 MB to a file | 4.2 MB | 16.0 MB | 12.0 MB | 11.8 MB | 18.0 MB | 21.5 MB | 32.8 MB | 10.8 MB | 16.0 MB | 47.0 MB | 16.7 MB | 34.0 MB | 29.4 MB | 27.6 MB | 30.7 MB | 620 MB | 8.7 MB |  | **2.1x smaller** than bare reqwest |
| size on disk, with its own libraries | 4.2 MB | 20.6 MB | 12.7 MB | 11.2 MB | 16.1 MB | 12.6 MB | 36.9 MB | 8.9 MB | 23.1 MB |  | 9.6 MB | 26.0 MB | 8.7 MB | 11.9 MB | 12.2 MB | 27.8 MB | 5.2 MB | 0.8 MB | 5.1x larger than bare hyper |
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
16 processors of an AMD EPYC 9135 16-Core Processor, Linux 7.0.0-44-generic, Debian 13, 2026-12-24 11:30 UTC, burl at 9efd207. The noise was 5% or less, except in print the version (6%), http, 6 bytes (11%), https, 6 bytes (9%), https, 300 MB to a file (7%), https, 300 MB (8%), http, 100 KB to a file (12%), https, 5 MB to a file (10%), http, 900 MB (12%).
<!-- end machine -->

The server is Apache on the same machine. The files lie on an ext4 file system in memory (`TMPDIR`), so that the speed of a disk doesn't decide.

## Repeat it

In a throwaway container with Debian 13, as root, with burl built:

```sh
test/setup.sh && test/rivals.sh /tmp/rivals
python3 test/bench.py out/curl 25 --rivals /tmp/rivals --json first.json
python3 test/bench.py out/curl 25 --rivals /tmp/rivals --second --json second.json
python3 test/table.py first.json second.json   # writes the table here, and the picture and the count in the README
```

The results behind this page: [first set](numbers.json), [second set](numbers-second.json).
