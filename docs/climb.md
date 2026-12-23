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

## Dropped

| Idea | What happened |
|---|---|
| Read 64, 128 or 256 KB of ciphertext at once | nothing: the socket is empty again before more than a record has come |
| HTTP/2 windows of 1, 16 and 64 MB for a stream, from 4 | nothing: 40 rounds of 300 MB took 165 to 172 ms with all of them, and with curl |
| Build for a fast start: optimise as one piece, leave out Blood's crash reporter and its block cache | http, 6 bytes: 870 to 835 µs, noise 9 µs; https: nothing. Not kept then, for 4%. It came back with the static file |
| Open the HTTP/2 window once to 1 GB, as wget2 does, which saves the server 184 messages | https, 300 MB: 369 ms against 377 to 384 on a slow machine, and no less work for the server |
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

Best in 13 of 19 tests against sixteen other programs, tied in 3, behind in 3. Before the static file and the batches it was 6, 5 and 8.

- **https, 300 MB without a file:** wget2 2.2.0 took 113 ms and burl 119, with 25 rounds each. On another machine burl was ahead of wget2 2.3.0, 129 against 159, so this one is close and depends on the machine. It's the next one to climb.
- **Print the version.** burl hands `--version` to curl, because the answer names curl's own libraries.
- **Size on disk.** 4.0 MB with its TLS library. The smallest is a client on hyper that knows no TLS, with 0.8.

The goal stays to win every row against every alternative.
