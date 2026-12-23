# Numbers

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

Measured with `test/bench.py` against Apache on the same machine: a virtual machine with 16 processors of an AMD Ryzen 9 9950X, Debian 13, all programs from Debian's packages. curl was measured twice in each run, and the two differed by up to 13%. [All results](numbers.json).
