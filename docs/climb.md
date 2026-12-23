# Making burl faster

What was tried, what it won and what it didn't, so that nobody tries it twice. Every step ran next to the version before it and next to a second copy of the same version, whose difference is the noise. Machine: 16 processors of an AMD EPYC 4584PX, Debian 13, Apache on the same machine.

**Start, at f9646e8, two runs of `test/bench.py`, median ms:** http, 6 bytes 1.03 / 0.85 · https, 6 bytes 5.44 / 6.86 · http, 300 MB to a file 89 / 83 · https, 300 MB 201 / 175 · 20 ms away 41.4 / 41.9 and 63.7 / 65.5. The best other program in each row: wget 2.28 / 2.17 · curl 13.10 / 16.09 · xh 106 / 99 · curl 196 / wget2 179 · wget 42.9 / 43.9 · curl 70.0 / 73.2.

The older numbers had burl behind xh and wget2 for 300 MB to a file. There each program wrote over a file that the one before it hadn't finished putting on disk. `test/bench.py` now starts from a new file, and measures writing over an old one as a row of its own.

Where the limit is: in "https, 300 MB" one thread of Apache is busy for 170 of 192 ms, so no client gets much faster. Changes there show in processor time, and in "https, 300 MB to a file", where the client is the slow side.

A trap: 5 MB from 20 ms away once took 1.4 s, and curl 1.6. That was the test. Loopback's packets of 64 KB keep Linux from opening the receive window. With packets of 1,500 bytes, as on a real network, every program takes about 0.3 s. The benchmark now uses those for its distant rows.

## Kept

| Change | Row | Before | After | Noise |
|---|---|---|---|---|
| HTTP/2 data is written from where it was received, not copied into an event first | https, 300 MB to a file in memory | 264 ms | 250 ms | 4 ms |
| OpenSSL reads the socket itself after the handshake, which spares two copies | the same | 250 ms | 237 ms | 4 ms |
| One write for each 16 KB instead of 4 KB and then 12 KB, in regular files only | https, 300 MB to a file on disk | 317 ms | 279 ms | 9 ms |
| One write for each read of a clear-text download, by keeping the unfinished block in front of the next read | http, 300 MB to a file on disk | 92 ms | 80 ms | 5 ms |
| Reads of up to 512 KB, from 256. 1 MB won no more | the same | 80 ms | 72 ms | 5 ms |

## Dropped

| Idea | What happened |
|---|---|
| Read 64, 128 or 256 KB of ciphertext at once | nothing: the socket is empty again before more than a record has come |
| HTTP/2 windows of 1, 16 and 64 MB for a stream, from 4 | nothing: 40 rounds of 300 MB took 165 to 172 ms with all of them, and with curl |
| Build for a fast start: optimise as one piece, leave out Blood's crash reporter and its block cache | http, 6 bytes: 870 to 835 µs, noise 9 µs; https: nothing. Not kept, because the build would have to patch Blood's runtime for 4%. musl would win more, but a static program can't open the system's OpenSSL or resolve names by the system's rules |
| Move a clear-text download with `splice`, without copying it into the program | tried in a C program: 60 ms for 300 MB to a file, plain reading and writing 56 |
| Empty an existing file, close it and open it again, as wget2 does by accident | not done. ext4 writes a file that was emptied and rewritten to disk when it's closed, so that a power cut can't leave it empty. Opening it twice avoids that: often 100 ms instead of 250 for 300 MB, for a protection that curl's users have |
| Ask the clock only when there is a time limit | 19,000 fewer calls, and 0.5% of processor time, less than the noise |
| Let OpenSSL keep its buffers between records | 1.5% of processor time, no more than the noise |

## Second set of inputs

After the first three kept changes, median ms, before / after / curl: https, 900 MB to a file 1257 / 884 / 1059 · https, 5 MB to a file 18.9 / 18.8 / 32.8 · http, 100 KB to a file 3.3 / 3.1 / 11.6 · http, 900 MB 354 / 369 / 359, where curl differs from itself by 28 · https, 300 MB, 2 processors 253 / 253 / 254, with 12% less processor time · https, 5 MB, 20 ms away 281 / 289 / 279, noise 8.

## Calls that fail

burl used to hand a refused connection or an unknown name to curl, although it already knew the answer. After a redirect that meant asking the first server twice. It now reports both itself, and `--proto =https` meeting http too. Median ms of 150 calls: refused 10.3 before, 1.7 after, curl 8.9 · unknown name 29.1 before, 9.7 after, curl 20.1.

## Against every rival

`test/rivals.sh` fetches the newest curl, xh, wget2, curlie and hurl, three downloaders in Go, and builds the least a client on hyper or reqwest can be. aria2, axel, pget and got open several connections. In a http download of 300 MB, the two bare clients were ahead of burl, 74 and 88 ms against 90. After the last two changes it takes 72, they take 84 and 82. On a noisier day all three were level. A C program that only copies from the socket to the file takes 77 with the same reads, and 77 with `splice`, which copies less. So what is left there is the kernel's work on the file. Two threads could overlap reading and writing. That wasn't tried: only a network faster than 4 GB/s would show it.

## What limits the rows that are behind

- **Memory over https, and size on disk.** OpenSSL takes 7.7 MB before a connection sends anything, measured with a C program that only opens it. A bare client on reqwest needs 6.5 MB in all, with a smaller TLS library built in. burl uses the machine's OpenSSL on purpose: it gets its security updates with the system.
- **Print the version.** burl hands `--version` to curl, because the answer names curl's own libraries.
- **Large downloads.** With 25 rounds of all seventeen programs, burl is 6 to 8% behind the best one in four of them: over an existing file, 300 MB over https, the same with two processors, and 900 MB over http. Part of that is the server: over https one thread of Apache is busy for 170 of 192 ms. An earlier 40 rounds of 300 MB over https had burl and both curls within 2%.

What comes next: a TLS library inside the program, smaller and faster to start than the system's OpenSSL, and name lookup without the C library. Then kernel TLS, and reading and writing side by side: a C program with two threads needs 51 ms for 300 MB to a file, burl 57, with a third more processor time.

The goal stays to win every row against every alternative.
