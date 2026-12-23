// Runs a program and prints its time and its processor time in microseconds, and its peak memory in KB, on descriptor 3. The kernel counts
// the starting process into a child's peak, so this has to be small. usage: launch PROGRAM ARGS...
#include <fcntl.h>
#include <spawn.h>
#include <stdio.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
extern char **environ;
int main(int n, char **a) {
    struct timespec s, e; struct rusage u; pid_t p; int r; (void)n;
    clock_gettime(CLOCK_MONOTONIC, &s);
    if (posix_spawnp(&p, a[1], 0, 0, a + 1, environ)) return 127;
    wait4(p, &r, 0, &u);
    clock_gettime(CLOCK_MONOTONIC, &e);
    dprintf(3, "%ld %ld %ld\n", (e.tv_sec - s.tv_sec) * 1000000 + (e.tv_nsec - s.tv_nsec) / 1000,
        (u.ru_utime.tv_sec + u.ru_stime.tv_sec) * 1000000 + u.ru_utime.tv_usec + u.ru_stime.tv_usec, u.ru_maxrss);
    return r != 0;
}
