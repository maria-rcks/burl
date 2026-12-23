/* The end of a program without memory, and the mark that the search for an original goes by. */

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
