# Numbers

<!-- count -->
Best in 6 of 19 tests, tied in 5, behind in 8.
<!-- end count --> The goal is to win every one.

<!-- table -->
| | burl | curl 8.14.1 | curl 8.24.0 | xh 0.26.3 | xh 0.24.0 | wget2 2.3.0 | wget2 2.2.0 | wget 1.25.0 | curlie 1.8.2 | HTTPie 3.2.4 | httpie-go 0.7.0 | aria2 1.37.0 | axel 2.17.14 | pget 0.2.1 | got 0.7.0 | hurl 8.1.0 | bare reqwest | bare hyper | against the best other |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| print the version | 4.5 ms | 4.3 ms | 2.3 ms | 0.8 ms | 1.6 ms | 1.4 ms | 6.8 ms | 1.5 ms | 0.9 ms | 120 ms | 1.5 ms | 4.6 ms | 1.1 ms |  |  | 4.1 ms |  |  | 5.8x slower than xh 0.26.3 |
| http, 6 bytes | 0.8 ms | 4.4 ms | 3.4 ms | 4.8 ms | 14.6 ms | 2.4 ms | 9.2 ms | 1.7 ms | 5.3 ms | 131 ms | 2.2 ms | 14.4 ms | 102 ms | 3.9 ms | 3.1 ms | 5.8 ms | 3.6 ms | 1.0 ms | **1.3x faster** than bare hyper |
| https, 6 bytes | 4.5 ms | 10.6 ms | 9.0 ms | 31.1 ms | 15.6 ms | 10.1 ms | 16.1 ms | 49.1 ms | 12.0 ms | 129 ms | 9.3 ms | 15.0 ms | 109 ms | 11.4 ms | 10.5 ms | 11.9 ms | 27.7 ms |  | **2.0x faster** than curl 8.24.0 |
| http, 300 MB to a file | 58.9 ms | 170 ms | 172 ms | 143 ms | 93.2 ms | 98.0 ms | 103 ms | 123 ms | 171 ms | 304 ms | 176 ms | 518 ms | 274 ms | 188 ms | 342 ms | 375 ms | 69.6 ms | 63.2 ms | **1.1x faster** than bare hyper |
| http, 300 MB over an existing file | 120 ms | 509 ms | 445 ms | 218 ms | 177 ms | 140 ms | 139 ms | 380 ms | 463 ms | 394 ms | 448 ms | 604 ms | 382 ms | 211 ms | 411 ms | 532 ms | 112 ms | 118 ms | 1.1x slower than bare reqwest |
| https, 300 MB to a file | 239 ms | 286 ms | 274 ms | 311 ms | 287 ms | 250 ms | 300 ms | 473 ms | 287 ms | 521 ms | 367 ms | 879 ms | 537 ms | 428 ms | 621 ms | 671 ms | 313 ms |  | tied with wget2 2.3.0 |
| https, 300 MB | 219 ms | 214 ms | 208 ms | 320 ms | 301 ms | 228 ms | 207 ms | 319 ms | 218 ms | 457 ms | 306 ms | 905 ms | 550 ms | 434 ms | 615 ms | 399 ms | 252 ms |  | 1.1x slower than wget2 2.2.0 |
| http, 6 bytes, 20 ms away | 42.2 ms | 48.8 ms | 47.5 ms | 49.0 ms | 64.3 ms | 45.0 ms | 58.1 ms | 44.5 ms | 52.6 ms | 260 ms | 45.6 ms | 197 ms | 145 ms | 91.0 ms | 90.5 ms | 49.7 ms | 47.3 ms | 42.6 ms | tied with bare hyper |
| https, 6 bytes, 20 ms away | 71.1 ms | 84.1 ms | 82.3 ms | 138 ms | 103 ms | 89.8 ms | 107 ms | 161 ms | 93.4 ms | 363 ms | 103 ms | 147 ms | 207 ms | 127 ms | 125 ms | 98.0 ms | 115 ms |  | **1.2x faster** than curl 8.24.0 |
| http, 100 KB to a file | 4.0 ms | 14.0 ms | 11.7 ms | 16.5 ms | 36.9 ms | 9.1 ms | 25.5 ms | 7.5 ms | 24.1 ms | 329 ms | 12.2 ms | 44.9 ms | 108 ms | 17.4 ms | 13.8 ms | 17.2 ms | 12.3 ms | 5.2 ms | **1.3x faster** than bare hyper |
| https, 5 MB to a file | 25.5 ms | 41.5 ms | 40.9 ms | 120 ms | 88.2 ms | 43.9 ms | 59.5 ms | 81.9 ms | 53.5 ms | 318 ms | 70.0 ms | 85.8 ms | 166 ms | 74.3 ms | 72.8 ms | 57.3 ms | 61.7 ms |  | **1.6x faster** than curl 8.24.0 |
| https, 900 MB to a file | 1025 ms | 1117 ms | 1090 ms | 1099 ms | 1058 ms | 1007 ms | 1142 ms | 1728 ms | 1146 ms | 2521 ms | 2312 ms | 3233 ms | 1954 ms | 2302 ms | 3253 ms | 2592 ms | 1254 ms |  | tied with wget2 2.3.0 |
| http, 900 MB | 280 ms | 280 ms | 260 ms | 571 ms | 341 ms | 268 ms | 293 ms | 303 ms | 278 ms | 525 ms | 416 ms | 2814 ms | 1390 ms | 1378 ms | 2360 ms | 2373 ms | 263 ms | 259 ms | 1.1x slower than bare hyper |
| https, 300 MB, 2 processors | 258 ms | 243 ms | 253 ms | 386 ms | 375 ms | 272 ms | 248 ms | 365 ms | 270 ms | 598 ms | 320 ms | 1321 ms | 718 ms | 692 ms | 856 ms | 521 ms | 316 ms |  | 1.1x slower than curl 8.14.1 |
| https, 5 MB, 20 ms away | 271 ms | 278 ms | 291 ms | 424 ms | 407 ms | 281 ms | 317 ms | 412 ms | 291 ms | 768 ms | 278 ms | 470 ms | 371 ms | 317 ms | 321 ms | 306 ms | 316 ms |  | tied with curl 8.14.1 |
| memory, http, 6 bytes | 2.7 MB | 12.6 MB | 9.1 MB | 6.7 MB | 15.7 MB | 6.9 MB | 18.7 MB | 5.7 MB | 12.6 MB | 42.1 MB | 8.4 MB | 17.8 MB | 5.1 MB | 11.4 MB | 10.2 MB | 16.5 MB | 4.8 MB | 2.7 MB | tied with bare hyper |
| memory, https, 6 bytes | 10.1 MB | 16.2 MB | 12.2 MB | 8.3 MB | 16.5 MB | 11.6 MB | 23.8 MB | 10.6 MB | 16.2 MB | 42.8 MB | 12.7 MB | 18.5 MB | 11.7 MB | 15.3 MB | 14.6 MB | 20.2 MB | 6.5 MB |  | 1.6x larger than bare reqwest |
| memory, https, 300 MB to a file | 10.1 MB | 16.2 MB | 12.3 MB | 10.7 MB | 17.1 MB | 21.5 MB | 32.7 MB | 10.6 MB | 16.2 MB | 47.1 MB | 16.6 MB | 33.9 MB | 28.2 MB | 18.5 MB | 23.8 MB | 620 MB | 8.5 MB |  | 1.2x larger than bare reqwest |
| size on disk, with its own libraries | 9.4 MB | 20.6 MB | 12.7 MB | 11.2 MB | 16.1 MB | 12.6 MB | 36.9 MB | 8.9 MB | 23.1 MB |  | 9.6 MB | 26.0 MB | 8.7 MB | 11.9 MB | 12.2 MB | 27.8 MB | 5.2 MB | 0.8 MB | 11.3x larger than bare hyper |
<!-- end table -->

Median times and median peak memory of 25 rounds. All programs fetch the same file from the same server and end with the same bytes, taking turns in random order. It's a tie when burl and the best other program are closer than the noise: what curl differs from itself in that test, and at least 5%.

## How each one ran

- Every program runs in its fastest mode that gives the same file. aria2, axel and got open 16 connections for files of 5 MB and more, pget the 4 it allows without asking. They need a server that can send parts of a file, and it sees many requests where burl sends one.
- A field is empty where a program can't do the test. "Bare hyper" speaks http only.
- xh and wget2 are here twice: the newest version, and the one Debian 13 has.
- burl hands `--version` to curl, so it loses "print the version" by its own detour.
- Over an existing file, wget2 is fast for a reason burl won't copy: it opens the file twice, which gets around ext4's protection for files that are emptied and written again. A download that can vanish in a power cut isn't faster, it's broken.
- Size on disk counts a program and the libraries it loads, without the C library. Python's HTTPie isn't one file and has no size here.
- The tests with a round trip of 20 ms run over loopback with a delay and packets of 1,500 bytes.
- The six tests before the ones for memory were never looked at while making burl faster: other sizes, and only two processors.
- A call that is handed over at once costs about 0.3 to 1 ms more than calling curl. After a refused certificate it costs 5 to 8 ms more.

## The machine

A virtual machine with <!-- machine -->
16 processors of an AMD EPYC 4584PX 16-Core Processor, Linux 7.0.0-44-generic, Debian 13, 2026-12-23 14:32 UTC, burl at 0da2eed. The noise was 5% or less, except in http, 300 MB over an existing file (7%), http, 900 MB (7%).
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
