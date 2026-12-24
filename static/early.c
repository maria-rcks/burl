/* Puts a large file on disk while it is still being written. ext4 does that when a file that was emptied and
   written again is closed, so that a power cut can't leave it empty. All at once at the end it takes as long as a
   third of the download; in a thread of its own it goes on beside it. The close after it still does its part, for
   whatever is left. One file at a time. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/futex.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <sys/syscall.h>
#include <unistd.h>
static _Atomic uint32_t steps; /* of a megabyte that are written; the highest bit means that no more will come */
static pthread_t thread;
static int file, runs;
#define OVER 0x80000000u
static void *flush(void *x) {
    uint64_t at = 0; (void)x;
    for (;;) {
        uint32_t s = atomic_load(&steps);
        if (s & OVER) return 0;
        if (s > at) { if (sync_file_range(file, (off_t)(at << 20), (off_t)((s - at) << 20), SYNC_FILE_RANGE_WRITE)) return 0; at = s; }
        else syscall(SYS_futex, &steps, FUTEX_WAIT_PRIVATE, s, 0, 0, 0);
    }
}
static void say(uint32_t s) { atomic_store(&steps, s); syscall(SYS_futex, &steps, FUTEX_WAKE_PRIVATE, 1, 0, 0, 0); }
/* `written` bytes of the file are there. The first call starts the thread. */
void burl_early(int fd, uint64_t written) {
    uint32_t s = written >> 20 < OVER ? (uint32_t)(written >> 20) : OVER - 1;
    if (runs) { say(s); return; }
    file = fd; atomic_store(&steps, s); runs = !pthread_create(&thread, 0, flush, 0);
}
/* Before the file is closed. */
void burl_early_end(void) { if (runs) { say(OVER); pthread_join(thread, 0); runs = 0; } }
