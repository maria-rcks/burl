/* Running the original curl, the end without memory, and the mark identifying this program. */

/* What happens when there is no memory left: curl's code for it, instead of the runtime's report with addresses.
   build.sh lets this take the place of the runtime's own function. */
#include <unistd.h>
_Noreturn void __blood_trap_arena_out_of_memory(const void *site) {
    static const char said[] = "curl: (27) Out of memory\n"; (void)site;
    if (write(2, said, sizeof said - 1)) {}
    _exit(27);
}

/* Every program of this family has this near the start of its file, and src/original.blood passes over a file that
   has it. strip keeps a note that is loaded. */
__attribute__((used, retain, section(".note.blood-tool"), aligned(4))) static const struct { unsigned name, text, kind; char who[12], what[8]; } mark = {
    sizeof "blood-tool", sizeof "burl", 1, "blood-tool", "burl"};

/* Each argument, including argv[0], ends in a zero byte. Keep all pointers within the borrow
   of words, including when execv fails and returns to Blood. */
#include <errno.h>
#include <string.h>
int burl_errno(void) { return errno; }
int burl_execv(const char *path, const char *words, size_t len, char **argv, size_t count) {
    const char *end = words + len;
    for (size_t i = 0; i + 1 < count; i++) {
        const char *zero = memchr(words, 0, end - words);
        if (!zero) { errno = EINVAL; return -1; }
        argv[i] = (char *)words;
        words = zero + 1;
    }
    if (count < 2 || words != end) { errno = EINVAL; return -1; }
    argv[count - 1] = NULL;
    return execv(path, argv);
}
