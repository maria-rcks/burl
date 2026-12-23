/* malloc for a program that lives for a moment: free blocks wait in lists by size and are never given
   back, large ones are mapped on their own. musl's malloc returns small blocks to the system at once,
   which cost jq a quarter of its time on some filters. One lock guards everything. */
#define _GNU_SOURCE
#include <errno.h>
#include <stdatomic.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>

/* In front of every block. `cap` is what fits. `back` is 0, or for an aligned block the distance to the
   block it was cut from. */
typedef struct { size_t cap, back; } Head;
#define H sizeof(Head)
#define HEAD(p) ((Head *)(p) - 1)
#define SMALL 1024
#define LARGE ((size_t)256 << 10)
#define CLASSES (SMALL / 16 + 33)
#define PAGE 4096
#define KEPT 4

static void *lists[CLASSES];
static _Alignas(16) char first[48 << 10];
static char *at = first, *end = first + sizeof first;
static size_t next_chunk = 256 << 10;
static Head *kept[KEPT]; /* large blocks just freed, for the next one of the same kind */
static atomic_flag lock = ATOMIC_FLAG_INIT;
static void take(void) { while (atomic_flag_test_and_set_explicit(&lock, memory_order_acquire)) __builtin_ia32_pause(); }
static void leave(void) { atomic_flag_clear_explicit(&lock, memory_order_release); }

/* Steps of 16 up to SMALL, then four sizes for each doubling. */
static unsigned class_of(size_t n) {
    if (n <= SMALL) return n ? (unsigned)((n + 15) / 16) - 1 : 0;
    unsigned top = 63 - __builtin_clzl(n - 1);
    return SMALL / 16 + (top - 10) * 4 + (unsigned)(((n - 1) >> (top - 2)) & 3);
}
static size_t size_of(unsigned c) {
    if (c < SMALL / 16) return (c + 1) * 16;
    c -= SMALL / 16;
    return ((size_t)5 + c % 4) << (8 + c / 4);
}
static void *map(size_t n) { void *p = mmap(0, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0); return p == MAP_FAILED ? 0 : p; }

static void *large(size_t n, int *fresh) {
    if (n > PTRDIFF_MAX - 2 * PAGE) return 0;
    size_t whole = (n + H + PAGE - 1) & ~(size_t)(PAGE - 1); Head *h = 0;
    take();
    for (int i = 0; i < KEPT; i++) if (kept[i] && kept[i]->cap >= n && kept[i]->cap / 2 <= n) { h = kept[i]; kept[i] = 0; break; }
    leave(); *fresh = !h;
    if (!h) { h = map(whole); if (!h) return 0; h->cap = whole - H; }
    h->back = 0; return h + 1;
}
static void *block(size_t n, int *fresh) {
    *fresh = 0;
    if (n > LARGE) return large(n, fresh);
    unsigned c = class_of(n); size_t cap = size_of(c); take(); void *p = lists[c];
    if (p) lists[c] = *(void **)p;
    else {
        if ((size_t)(end - at) < cap + H) {
            size_t want = next_chunk < cap + H ? (cap + H + PAGE - 1) & ~(size_t)(PAGE - 1) : next_chunk; char *m = map(want);
            if (!m) { leave(); return 0; }
            at = m; end = m + want; if (next_chunk < (size_t)4 << 20) next_chunk *= 2;
        }
        p = at + H; at += cap + H; HEAD(p)->cap = cap; HEAD(p)->back = 0;
    }
    leave(); return p;
}
static size_t cap_of(void *p) { return HEAD(p)->cap; }

void *malloc(size_t n) { int f; void *p = block(n, &f); if (!p) errno = ENOMEM; return p; }
void free(void *p) {
    if (!p) return;
    if (HEAD(p)->back) p = (char *)p - HEAD(p)->back;
    size_t cap = HEAD(p)->cap;
    if (cap <= LARGE) { unsigned c = class_of(cap); take(); *(void **)p = lists[c]; lists[c] = p; leave(); return; }
    Head *h = HEAD(p);
    if (cap <= (size_t)4 << 20) { take(); for (int i = 0; i < KEPT; i++) if (!kept[i]) { kept[i] = h; h = 0; break; } leave(); if (!h) return; }
    int e = errno; munmap(h, cap + H); errno = e;
}
void *calloc(size_t a, size_t b) {
    size_t n; int f; if (__builtin_mul_overflow(a, b, &n)) { errno = ENOMEM; return 0; }
    void *p = block(n, &f); if (!p) { errno = ENOMEM; return 0; }
    return f ? p : memset(p, 0, n);
}
void *realloc(void *p, size_t n) {
    if (!p) return malloc(n);
    size_t cap = cap_of(p);
    if (n <= cap && (cap <= LARGE || n > cap / 4)) return p;
    if (!HEAD(p)->back && cap > LARGE && n > LARGE && n <= PTRDIFF_MAX - 2 * PAGE) {
        size_t whole = (n + H + PAGE - 1) & ~(size_t)(PAGE - 1); Head *h = mremap(HEAD(p), cap + H, whole, MREMAP_MAYMOVE);
        if (h == MAP_FAILED) { errno = ENOMEM; return 0; }
        h->cap = whole - H; return h + 1;
    }
    void *q = malloc(n); if (!q) return 0;
    memcpy(q, p, n < cap ? n : cap); free(p); return q;
}
void *memalign(size_t align, size_t n) {
    if (align & (align - 1)) { errno = EINVAL; return 0; }
    if (align <= 16) return malloc(n);
    if (n > PTRDIFF_MAX - align - H) { errno = ENOMEM; return 0; }
    char *p = malloc(n + align + H); if (!p) return 0;
    if (!((uintptr_t)p & (align - 1))) return p;
    char *q = (char *)(((uintptr_t)p + H + align - 1) & ~(uintptr_t)(align - 1)); size_t back = (size_t)(q - p);
    HEAD(q)->cap = HEAD(p)->cap - back; HEAD(q)->back = back; return q;
}
void *aligned_alloc(size_t align, size_t n) { return memalign(align, n); }
int posix_memalign(void **out, size_t align, size_t n) {
    if (align < sizeof(void *) || (align & (align - 1))) return EINVAL;
    int e = errno; void *p = memalign(align, n); errno = e; if (!p) return ENOMEM; *out = p; return 0;
}
size_t malloc_usable_size(void *p) { return p ? cap_of(p) : 0; }
