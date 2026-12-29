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

## One static file

The largest step so far: AWS-LC inside the program where it opened the system's OpenSSL before, name lookup without the C library, and musl. Medians on the same machine, before and after: https, 6 bytes 5.31 / 1.56 ms · http, 6 bytes 0.72 / 0.45 · refused 0.57 / 0.33 · memory over https 9.6 / 3.5 MB · https, 300 MB to a file on disk 241 / 182 ms, curl 237 · size with its TLS library 9.4 / 4.1 MB. https, 300 MB without a file stayed level, because everybody waits for the server there.

## What a start costs

Following the curl that is here made each call find out which one that is. On a slow virtual machine, median µs of 1,200 to 1,500 calls, where two copies of one program differ by 10:

| | http, 6 bytes | https, 6 bytes |
|---|---|---|
| before, with one fixed version | 1,334 | 4,110 |
| curl's whole file read at every call | 1,790 | 5,044 |
| only the part with the version, 64 KB | 1,516 | 4,752 |
| a note beside burl: two system calls, nothing opened | 1,402 | 4,154 |
| the same, and what a call runs side by side in the file | 1,267 | 3,918 |

The two calls take 3 µs. The rest was memory: every page of the program that a call touches has to be mapped first, and the 1,300 functions of a call lay scattered over 3 MB. `static/order.txt` names them in the order of their first use, and the linker follows it. Memory over http fell from 1.4 to 0.9 MB, too. The rows were measured in two runs, so compare them roughly.

## Large downloads over https

The log said here that nobody gets much faster at 300 MB over https, because one thread of the server is busy all the time. That was wrong: a client can make that thread's work cheaper. burl slept after each record, and the server had to wake it 6,000 times.

| Change | Row | Before | After | Noise |
|---|---|---|---|---|
| More than a megabyte to come: let 256 KB gather in the socket, for 2 ms at most, and never close to a time limit | https, 300 MB | 155 ms, 86 ms of processor time | 129 ms, 53 | 8 ms |
| Write what one read brought with one call | https, 300 MB to a file on disk | 167 ms | 146 ms | 2 ms |

Memory grows from 3.8 to 4.5 MB for that. Batches of 128 KB were as fast to disk but not without one, 512 KB won nothing more.

## Room in the socket and on the disk

Measured on another machine, 16 processors of an AMD EPYC 9135, whose times swing by a tenth and more from one call to the next. So every number is the median of 30 to 100 rounds in which the programs took turns, with ext4 in memory for files.

| Change | Row | Before | After | Best other program |
|---|---|---|---|---|
| Keep curl's answer to `--version` beside burl, with the marks of every file it comes from | print the version | 13.6 ms | 1.1 ms | xh 1.9 |
| Open the receive window to 4 MB as soon as a large reply begins. By itself it grows with what was read, a step per round trip | https, 5 MB, 20 ms away | 287 ms | 229 ms | wget2 288 |
| Let 2 MB gather in the socket instead of 256 KB, take 256 KB of ciphertext with one call, and give HTTP/2 a window of 64 MB | https, 300 MB | 203 ms, 113 ms of processor time | 188 ms, 96 | wget2 241 |
| the same | https, 300 MB to a file | 174 ms | 146 ms | wget2 203 |
| Set room aside in the file, 8 MB at a time, and read up to where a large page ends | http, 300 MB to a file | 76 ms | 66 ms | bare hyper 80 |
| Put an overwritten file on disk in a thread of its own while the download goes on. ext4 does it when the file is closed, all at once | http, 300 MB over an existing file | 102 ms | 78 ms | wget2 103 |

Room is set aside with `fallocate`, without changing the length of the file. A download that breaks off gives back what it didn't need. One that is killed can't: up to 8 MB then stay with the file until it's written again or removed.

## Dropped

| Idea | What happened |
|---|---|
| Read 64, 128 or 256 KB of ciphertext at once | nothing: the socket is empty again before more than a record has come |
| HTTP/2 windows of 1, 16 and 64 MB for a stream, from 4 | nothing: 40 rounds of 300 MB took 165 to 172 ms with all of them, and with curl |
| Build for a fast start: optimise as one piece, leave out Blood's crash reporter and its block cache | http, 6 bytes: 870 to 835 µs, noise 9 µs; https: nothing. Not kept then, for 4%. It came back with the static file |
| Open the HTTP/2 window once to 1 GB, as wget2 does, which saves the server 184 messages | https, 300 MB: 369 ms against 377 to 384 on a slow machine, and no less work for the server |
| Read and write in two threads, once more, with the second machine | 69 ms against 69 for one thread. The two copies get in each other's way in the memory |
| Set room aside on tmpfs, too | 300 MB written in 19 ms instead of 15, so it's done only on ext4 and in containers |
| Pieces of 1 or 2 MB for a file | 48 and 55 ms for 300 MB, against 44 with 512 KB |
| Read and write in two threads | tried in a C program: 51 ms for 300 MB to a file against 57, for a third more processor time. Not worth it |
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

## Where it stands

Two rows can't be won:

- **http, 6 bytes, 20 ms away** is two round trips, 40 ms, for everybody. What burl can save is under one.
- **Size on disk.** The smallest is a client on hyper that knows no TLS, with 0.8 MB. The cryptography of AWS-LC alone takes more.

The goal stays to win every other row against every alternative.

## Clear HTTP to a new tmpfs file

With a known response length, burl used to wait up to 2 ms for 2 MiB to gather whenever more than 1 MiB remained. A server keeping the connection open could finish the response without waking the reader. The clear HTTP reader now stops gathering below 2 MiB and keeps the existing receive window.

These are median milliseconds from two separate interleaved comparisons against 56b563d and curl 8.14.1. The client and a loopback HTTP/1.1 server shared one pinned Linux x86-64 core. Each transfer wrote a new file on tmpfs. The server used sendfile from a repeating 4 MiB source and kept the connection open. For the paced cases it paused for 350 microseconds before the final 1,408 KiB. Each program had one warm-up per size. Each output was checked by SHA-256 outside the timed interval. Burl had a version note pointing to a non-executable copy of curl, so it could not hand off.

| Payload | Rounds | Before | After | curl |
|---|---:|---:|---:|---:|
| 128 KiB | 21 | 1.43 | 1.37 | 11.66 |
| 1.5 MiB, paced | 21 | 5.45 | 3.87 | 13.18 |
| 4 MiB | 21 | 7.32 | 7.11 | 16.32 |
| 5 MiB, paced | 21 | 8.71 | 8.60 | 17.42 |
| 16 MiB | 21 | 24.11 | 24.32 | 32.18 |
| 300 MiB | 9 | 385.58 | 391.18 | 332.15 |
| 1.5 MiB, paced, repeat | 13 | 5.63 | 4.08 | 13.66 |
| 300 MiB, repeat | 15 | 381.20 | 377.14 | 336.51 |

The paced 1.5 MiB case improved in all 34 pairs. The 300 MiB result was inconclusive against the earlier build and still slower than curl. In the repeat, median client kernel time was 328 ms for burl and 252 ms for curl. Smaller tmpfs reads did not fix it. With 128 KiB reads the median was 373 ms against 363 ms before in 13 rounds. The repeat included 32 and 16 KiB variants at 423 and 442 ms. All three were discarded. Wget2 was unavailable and the disk-backed case remains unverified.

### Offset the receive destination for large clear downloads

The gap remained with output discarded. In five rounds at 300 MiB, f342dd3 used 160 ms of kernel time with no writes and curl used 61 ms writing to /dev/null. Leaving the loopback receive window to Linux doubled the number of reads without a clear win.

For large, length-delimited HTTP/1 downloads to a buffered regular file, leave 1 KiB before the held bytes and the next read. This changes where the kernel copies the data while preserving the file boundaries and read sizes. The result is consistent with a cost for copying between similar offsets within pages on this EPYC 7B13. The hardware cause is unverified.

Same pinned loopback setup as above, randomized order within each round, one warm-up, SHA-256 checked for every file, fallback disabled. Median wall times in ms with uninstrumented clients follow. The second sender used ordinary socket sends from memory.

| Sender | Payload | Rounds | f342dd3 | Offset | curl 8.14.1 |
|---|---|---:|---:|---:|---:|
| sendfile | 1.5 MiB, paced | 13 | 4.08 | 3.86 | 14.17 |
| sendfile | 300 MiB | 13 | 373.63 | 255.68 | 334.14 |
| send | 128 KiB | 7 | 1.43 | 1.39 | 10.78 |
| send | 4 MiB | 7 | 5.62 | 5.90 | 16.57 |
| send | 16 MiB | 7 | 17.05 | 17.54 | 29.32 |
| send | 300 MiB | 7 | 298.12 | 276.97 | 362.08 |

At 300 MiB with sendfile, the offset beat both others in all 13 rounds. Median kernel time fell from 331 to 215 ms (curl 259). Minor faults rose from 194 to 284 (curl 690). Writes stayed at 602 (curl 36,865), counted through Linux process I/O accounting. In five separate runs timed with the thread CPU clock, burl spent 159 then 41 ms in 602 receive calls, and 176 then 168 ms writing. Curl spent 57 ms in 3,074 receives and 231 ms in 21,503 buffered fwrite calls. Profiling adds overhead, especially with many calls. The gain depends on the sender. Other processors, remote transfers and disk-backed output remain unverified.

### Reserve room for successive padded reads

With ordinary socket sends, b277864 lost to f342dd3 in 28/36 and 24/36 pairs at 4 MiB (median paired increases of 0.259 and 0.183 ms). At 16 MiB it lost 21/36 twice (0.201 and 0.178 ms). Both sizes added about 100 minor faults. A short first read can fit with padding and then a full read plus padding needs more room.

Reserving the largest aligned read up front reduced those faults but raised them from 194 to 228 at 1,152 KiB and lost 18/24 pairs there. Instead, reserve only while more than one normal read remains above the bulk threshold. This leaves the offset, read lengths and write boundaries alone.

Same loopback setup and checks as above. Each block used a shuffled sequence of all client orders, repeated for 48 rounds or sampled without replacement for 12. Times are medians in ms. The last two columns show the median of the paired differences (new minus reference) and new wins/losses. The new build beat curl in every pair. Repeated blocks are listed in run order.

| Sender and KiB | Rounds | f342dd3 | b277864 | New | curl 8.14.1 | vs f342dd3 | vs b277864 |
|---|---:|---:|---:|---:|---:|---:|---:|
| send 960 | 24 | 2.326 | 2.363 | 2.352 | 12.042 | -0.018 (14/10) | +0.090 (10/14) |
| send 1152 | 24 | 2.467 | 2.440 | 2.455 | 11.669 | -0.068 (14/10) | +0.056 (11/13) |
| send 1536 | 24 | 3.258 | 3.350 | 3.333 | 13.624 | +0.119 (10/14) | +0.120 (10/14) |
| send 1792 | 24 | 3.413 | 3.800 | 3.518 | 13.371 | +0.146 (5/19) | -0.285 (19/5) |
| send 4096 | 48 | 5.664 | 5.870 | 5.627 | 15.753 | +0.028 (22/26) | -0.214 (33/15) |
| send 16384 | 48 | 18.775 | 18.963 | 18.877 | 33.111 | +0.301 (23/25) | -0.017 (24/24) |
| send 16384 | 48 | 17.874 | 18.195 | 17.666 | 31.481 | -0.069 (27/21) | -0.412 (30/18) |
| send 4096 | 48 | 5.362 | 5.792 | 5.605 | 15.583 | +0.216 (18/30) | -0.099 (28/20) |
| paced 1536 | 24 | 3.489 | 3.401 | 3.529 | 12.266 | +0.060 (10/14) | +0.064 (10/14) |
| sendfile 307200 | 12 | 374.142 | 254.445 | 250.404 | 321.675 | -120.703 (12/0) | -0.742 (8/4) |

At 4 MiB median client CPU fell from 4.174 to 3.945 ms and from 4.109 to 3.918 ms against b277864. At 16 MiB it fell from 13.994 to 13.753 ms and from 13.496 to 13.145 ms. The 16 MiB wall time was inconclusive. Both sizes fell from 295 to 229 minor faults, still above the 194–195 of f342dd3. Separate eight-round measurements with a small launcher to exclude Python's memory footprint gave median peak RSS of 1,836 KiB at both sizes, down from 1,974 and 1,954 KiB (f342dd3 used 1,576 and 1,558 KiB). The static binary grew by 64 bytes to 4,346,312 bytes. The paced median rose 0.128 ms against b277864 with the reservation inactive. This test does not establish a speedup for small transfers.

### Fit padding and held bytes inside the normal read

The 1,792 KiB socket send slowdown repeated. Against f342dd3, 13bb3ea lost 32 of 48 pairs twice, with median paired costs of 0.095 and 0.107 ms. The paced 1,536 KiB loss against b277864 did not repeat. The reservation was inactive, faults were equal and 13bb3ea won 27 of 48 twice. Allocating a fresh buffer instead of growing the old one left the 1,792 KiB fault count essentially unchanged and won 47 of 96 against 13bb3ea. That experiment was discarded.

The new version limits a clear read when padding, held bytes and the requested read together would exceed 512 KiB. In that case it leaves room for the padding by ending one file block earlier. It no longer needs a larger reservation.

The first nine rows are the initial interleaved comparison, the rest a separate repeat. Each 120-round block used every order of the five clients once. Smaller blocks sampled shuffled orders. As above, each file was new on tmpfs, every SHA-256 was checked outside the timed interval and fallback was disabled. Times are median ms. Each comparison gives median paired difference (new minus reference) and wins/losses. The new build beat curl in every pair.

| Sender and KiB | Rounds | f342dd3 | b277864 | 13bb3ea | New | curl 8.14.1 | vs f342dd3 | vs b277864 | vs 13bb3ea |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| send 960 | 24 | 2.137 | 2.218 | 2.214 | 2.291 | 11.553 | 0.163 (8/16) | 0.065 (9/15) | 0.058 (10/14) |
| send 1152 | 24 | 2.372 | 2.452 | 2.395 | 2.333 | 11.729 | -0.013 (14/10) | -0.01 (12/12) | 0.032 (11/13) |
| send 1792 | 48 | 3.146 | 3.511 | 3.261 | 3.203 | 12.656 | 0.018 (21/27) | -0.328 (39/9) | -0.111 (27/21) |
| paced 1536 | 48 | 4.138 | 3.892 | 3.883 | 3.9 | 13.708 | -0.168 (32/16) | 0.004 (23/25) | 0.029 (22/26) |
| send 4096 | 24 | 5.317 | 5.719 | 5.275 | 5.331 | 15.64 | -0.016 (12/12) | -0.458 (23/1) | -0.101 (14/10) |
| send 16384 | 24 | 17.178 | 16.918 | 16.989 | 17.105 | 30.246 | -0.261 (16/8) | -0.043 (12/12) | -0.246 (14/10) |
| paced 1536 | 48 | 3.719 | 3.6 | 3.576 | 3.575 | 13.165 | -0.138 (29/19) | 0.029 (23/25) | 0.03 (22/26) |
| send 1792 | 48 | 3.771 | 4.194 | 3.799 | 3.724 | 14.429 | 0.069 (20/28) | -0.36 (35/13) | 0.072 (22/26) |
| sendfile 307200 | 12 | 394.969 | 262.14 | 263.611 | 258.571 | 332.397 | -120.206 (12/0) | 3.264 (5/7) | -5.258 (8/4) |
| send 1792 | 120 | 3.382 | 3.675 | 3.523 | 3.376 | 13.352 | 0.04 (56/64) | -0.259 (99/21) | -0.113 (76/44) |
| paced 1536 | 120 | 4.07 | 3.896 | 3.992 | 3.919 | 13.611 | -0.126 (79/41) | 0.091 (50/70) | 0.029 (58/62) |
| send 960 | 30 | 2.462 | 2.415 | 2.36 | 2.481 | 12.28 | 0.033 (14/16) | -0.066 (16/14) | 0.1 (11/19) |
| send 1152 | 30 | 2.419 | 2.453 | 2.398 | 2.506 | 11.831 | 0.09 (12/18) | 0.067 (14/16) | 0.034 (13/17) |
| send 4096 | 30 | 5.766 | 5.92 | 5.703 | 5.385 | 16.037 | -0.109 (19/11) | -0.423 (29/1) | -0.22 (23/7) |
| send 16384 | 30 | 16.794 | 17.093 | 16.695 | 16.501 | 29.563 | -0.149 (17/13) | -0.45 (22/8) | -0.36 (17/13) |
| paced 1536 | 120 | 4.032 | 4.044 | 3.931 | 3.956 | 14.094 | -0.131 (81/39) | -0.072 (67/53) | 0.012 (56/64) |
| send 1792 | 120 | 3.251 | 3.613 | 3.405 | 3.302 | 13.046 | 0.0 (60/60) | -0.281 (98/22) | -0.078 (71/49) |
| sendfile 307200 | 12 | 392.78 | 268.638 | 259.541 | 267.05 | 330.272 | -130.809 (12/0) | -4.79 (8/4) | 5.899 (2/10) |

At 1,792 KiB, the two 120-round blocks reduced median client CPU from 2.401 to 2.279 ms and 2.330 to 2.236 ms against 13bb3ea. Median minor faults fell from 229 to 195. In 20 separate runs, median peak RSS was 1,708 KiB, matching f342dd3, against 2,092 for b277864 and 1,836 for 13bb3ea. The executable grew by 128 bytes to 4,346,440. The small controls and paced case lost more pairs than they won against 13bb3ea. At 300 MiB the two blocks disagreed against 13bb3ea, with the repeat slower by 5.899 ms paired. Both retained the gain over f342dd3 and curl. These measurements cover one Linux loopback host and tmpfs only.

### Hand explicit non-GET methods to curl before reading its version

POST remains a handoff. When the initial scan reaches an explicit non-GET method through unambiguous switches, curl can take over immediately. A missing original still goes through normal error handling. If an earlier option might take a value, the full parser decides.

These are separate measurements from [the original POST comparison](numbers.md). On one pinned EPYC core, curl 8.14.1 and the wrapper ran in rotating order against a disposable loopback server returning six bytes to `-sS -X POST`. The same curl ran twice for noise. The launcher measured through process exit. Every timed call had to issue one POST, receive the expected bytes and exit successfully. A separate forwarding program checked the argument bytes and handoff count, including requests with binary stdin. With a valid version note, the wrapper already avoided reading curl's version from the executable.

Median elapsed times in ms. The two 150-round baseline blocks included the existing bypass switch, which took 10.848 and 10.838 ms. The 210-round comparison included it too (10.267 and 10.019 ms). The 300-round repeat reversed the same orders in its second block. Paired differences are new minus 7062cf8, with wins/losses.

| Rounds | curl | curl again | Old, note | New, note | Old, no note | New, no note | Paired, note | Paired, no note |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 150 | 10.394 | 10.389 | 10.969 | | 11.110 | | | |
| 150 | 10.225 | 10.079 | 10.843 | | 11.053 | | | |
| 210 | 9.476 | 9.623 | 10.137 | 10.310 | 10.386 | 10.371 | +0.104 (98/112) | −0.148 (121/89) |
| 210 | 9.410 | 9.523 | 10.207 | 10.033 | 10.303 | 10.149 | −0.006 (106/104) | −0.093 (115/95) |
| 300 | 10.362 | 10.413 | 10.987 | 11.026 | 11.117 | 10.949 | −0.030 (154/146) | −0.204 (174/126) |
| 300 | 10.269 | 10.161 | 11.050 | 11.024 | 11.103 | 10.954 | −0.116 (167/133) | −0.242 (185/115) |

Without a note, median CPU time in the repeat fell from 10.487 to 10.376 ms and 10.482 to 10.361 ms. Linux process accounting showed four fewer reads, about 65 KiB less input and 731 minor faults instead of 748. With a note the time difference was inconclusive. Median peak RSS across the repeat was about 12,000 KiB for all clients. The static wrapper grew 640 bytes to 4,347,080 bytes. Direct curl still won most pairs, with 0.642–0.692 ms median paired overhead for the new handoff without a note in the repeat.

### Pack the arguments for curl together

After ceffe39, each argument still needed its own arena C string. Adding 32 headers to `-sS -X POST` added 64 arguments and 64 system calls before curl started. The new handoff keeps all the zero-terminated arguments in one byte buffer. A small C function fills the pointer array and calls execv while it borrows both buffers. POST still runs curl.

The same six-byte loopback response as above, on one pinned Linux core with curl 8.14.1 and no version note. Each block rotated six clients in shuffled order for 120 rounds, then repeated with the orders reversed. The controls were a second copy of ceffe39, the same curl again and ceffe39 with BLOOD_TOOLS_OFF=1. Every timed call had to make one POST and return the expected bytes and status. Times are median ms through exit. Differences are paired, new minus ceffe39.

| Extra headers | Order | curl | Bypass | ceffe39 | New | Difference (wins/losses) | CPU difference |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | Forward | 10.834 | 11.492 | 11.711 | 11.470 | +0.053 (58/62) | −0.016 |
| 0 | Reverse | 10.627 | 11.476 | 11.089 | 11.198 | −0.001 (60/60) | +0.053 |
| 32 | Forward | 10.601 | 11.786 | 11.720 | 11.437 | −0.351 (75/45) | −0.401 |
| 32 | Reverse | 11.524 | 12.485 | 12.530 | 12.154 | −0.350 (77/43) | −0.354 |
| 128 | Forward | 10.905 | 13.043 | 12.875 | 11.786 | −1.238 (100/20) | −1.266 |
| 128 | Reverse | 11.017 | 13.446 | 13.620 | 11.866 | −1.562 (106/14) | −1.496 |

The short POST showed no reliable improvement. Its paired overhead against curl was 0.818 and 0.598 ms. Median paired differences between duplicates reached 0.192 ms for ceffe39 and 0.165 ms for curl. Peak RSS medians stayed near 12,000 KiB. The executable grew by 960 bytes to 4,348,040.

Separate traces counted 25, 89 and 282 system calls through execve before the change and 20, 20 and 21 after it. Each POST handed off once. With 128 headers the argument preparation used two heap allocations instead of eight and one arena C string for the path instead of 262 for the path, name and arguments. In separate instrumented builds the median CPU time from entering argument preparation to calling the foreign function fell from 1.206 to 0.047 ms. That interval excludes the new C function, which the elapsed measurements include.

Native GET with a non-executable original took 35 system calls in both builds. Initial 60-round blocks gave paired differences of +0.027 and +0.003 ms. Two 480-round blocks with duplicate copies of each build gave +0.005 and −0.006 ms, within the variation between copies. These measurements cover synthetic headers and one shared host.

### Search the fixed folders before reading PATH

With 4cbb746, even a curl found in the first folder paid for collecting and deduplicating every folder on PATH. Both original discovery and version-note validation now check the fixed folders in order and defer reading PATH until they run out. An absolute BURL_ORIGINAL still selects just that file.

The six-byte POST above still hands off to curl 8.14.1. In two interleaved 60-round profiles, finding /usr/bin/curl on a six-entry system PATH took 114 and 139 µs of CPU before, 110 and 128 µs after. Heap allocation counts fell from 22 to 14. With 64 synthetic absolute folders repeated four times, lookup fell from 264 and 258 µs to 123 and 114 µs, from 601 allocations to 14 and from 61,088 requested bytes to 3,584. Explicit lookup used 14 allocations throughout. The long PATH lost one mmap, leaving 20 system calls through execve on both paths.

Separate uninstrumented comparisons on one pinned Linux core rotated both builds, explicit lookup on each, a duplicate of 4cbb746 and two copies of direct curl. Each pair of blocks reversed client order. Times are paired medians in ms for automatic lookup without a version note. Wins and losses compare the new build with 4cbb746. Ties are omitted.

| PATH | Rounds | Wall difference (wins/losses) | CPU difference | Wall overhead vs curl |
|---|---:|---:|---:|---:|
| System | 175 | −0.186 (103/72) | −0.155 | 0.455 |
| System | 175 | +0.062 (80/94) | +0.068 | 0.602 |
| System | 210 | +0.009 (105/105) | −0.026 | 0.753 |
| System | 210 | +0.037 (103/107) | +0.017 | 0.742 |
| Long | 175 | −0.099 (98/76) | −0.101 | 0.671 |
| Long | 175 | −0.041 (90/85) | −0.067 | 0.780 |
| Long | 210 | +0.051 (101/109) | −0.014 | 0.583 |
| Long | 210 | −0.331 (126/84) | −0.319 | 0.497 |

The short POST showed no dependable end-to-end gain. Duplicate differences reached 0.213 ms. With 128 headers the system PATH lost 62 of 112 pairs (+0.136 and +0.160 ms), the long PATH 55 of 112 (+0.102 and −0.162 ms), with duplicate differences up to 0.399 ms. Peak RSS medians stayed near 12,000 KiB. The binary grew by 192 bytes to 4,348,232.

With a valid version note and a non-executable curl in a private mount namespace, automatic native GET on the long PATH won 245 and 257 of 300 pairs (−0.132 and −0.130 ms). On the system PATH it lost 166 and 158 (+0.011 and +0.007 ms, duplicate +0.005 and +0.007 ms). The measurements cover loopback and synthetic environments on this host only.

### Check loader settings as bytes

When deciding whether to use saved version output, check the raw environment keys for the ASCII prefixes `LD_` and `GLIBC_`. Invalid bytes after a prefix still count. The system environment API still copies the entries, including values, and the check for /etc/ld.so.preload is unchanged.

On one pinned Linux core with curl 8.14.1, six synthetic settings were supplemented with 0, 128 or 256 generated keys and varying value lengths. Valid-cache and GET runs also enabled burl's handoff diagnostic. Separate instrumented builds measured collection and key checking. With 256 added keys, collection still took 136–143 µs and 542–544 heap allocations. Key checking alone went from 256 allocations (16,384 requested bytes) to zero and from 16.2 to 8.4 µs CPU with stale records, 17.5 to 8.5 µs with valid records. The six-setting control allocated nothing in the key check on either build. An earlier byte-prefix helper also removed those allocations but lost 201 of 360 stale pairs at 256 extra keys in a repeat and was discarded.

Uninstrumented clients ran in rotating shuffled order and then in reverse. Each build had a duplicate. Stale runs included two direct curl controls. Only the saved size of /etc/ld.so.cache changed. Output bytes, stderr and exit status were checked throughout. The repeat varied the first letter of the generated keys. Below are median paired elapsed differences in µs against 3545dc3, in run order. Losses count slower calls across both orders.

| Added keys | Case | First pair of blocks | Varied keys | Losses |
|---:|---|---:|---:|---:|
| 0 | Valid | −2, +2.5 | | 247/500 |
| 128 | Valid | +3.5, +8 | +5.5, −0.5 | 568/1100 |
| 256 | Valid | −8.5, −11 | −12.5, −14 | 496/1100 |
| 0 | Stale | +51.5, −109 | | 118/240 |
| 128 | Stale | +22, −24 | +10.5, +89.5 | 309/600 |
| 256 | Stale | +71, +105 | −37, −59 | 307/600 |

Valid calls at 256 extra keys saved 8–13 µs paired CPU. Duplicate builds also varied by several µs. Peak RSS medians there rose from 1,432–1,440 to 1,440–1,444 KiB. Stale elapsed time was inconclusive and remained 0.622–1.097 ms behind direct curl. Native loopback GET lost 108, 106 and 103 of 200 pairs respectively, with paired differences of +15.5/+5.5, +3/+16.5 and +25/−17.5 µs. GET does not call the version-output check. The executable shrank by 768 bytes to 4,347,464.
