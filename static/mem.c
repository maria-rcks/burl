/* memcpy, memmove, memset and memchr with AVX2, for a program linked with musl, whose own are made to
   be small. bed and bq move many short pieces of text, and those go through here. */
#include <immintrin.h>
#include <stddef.h>
#include <stdint.h>
typedef __m256i V;
#define LOAD(p) _mm256_loadu_si256((const V *)(p))
#define STORE(p, v) _mm256_storeu_si256((V *)(p), v)

__attribute__((no_builtin)) void *memmove(void *restrict_dst, const void *src, size_t n) {
    char *d = restrict_dst; const char *s = src;
    if (n <= 16) {
        /* two loads that may overlap cover every length, and nothing is stored before both are read */
        if (n >= 8) { uint64_t a, b; __builtin_memcpy_inline(&a, s, 8); __builtin_memcpy_inline(&b, s + n - 8, 8); __builtin_memcpy_inline(d, &a, 8); __builtin_memcpy_inline(d + n - 8, &b, 8); return d; }
        if (n >= 4) { uint32_t a, b; __builtin_memcpy_inline(&a, s, 4); __builtin_memcpy_inline(&b, s + n - 4, 4); __builtin_memcpy_inline(d, &a, 4); __builtin_memcpy_inline(d + n - 4, &b, 4); return d; }
        if (n >= 2) { uint16_t a, b; __builtin_memcpy_inline(&a, s, 2); __builtin_memcpy_inline(&b, s + n - 2, 2); __builtin_memcpy_inline(d, &a, 2); __builtin_memcpy_inline(d + n - 2, &b, 2); return d; }
        if (n) *d = *s;
        return d;
    }
    if (n <= 32) { __m128i a = _mm_loadu_si128((const __m128i *)s), b = _mm_loadu_si128((const __m128i *)(s + n - 16)); _mm_storeu_si128((__m128i *)d, a); _mm_storeu_si128((__m128i *)(d + n - 16), b); return d; }
    if (n <= 64) { V a = LOAD(s), b = LOAD(s + n - 32); STORE(d, a); STORE(d + n - 32, b); return d; }
    if (n <= 128) { V a = LOAD(s), b = LOAD(s + 32), c = LOAD(s + n - 64), e = LOAD(s + n - 32); STORE(d, a); STORE(d + 32, b); STORE(d + n - 64, c); STORE(d + n - 32, e); return d; }
    if ((uintptr_t)d - (uintptr_t)s >= n) {
        if (n >= 2048 && ((uintptr_t)s - (uintptr_t)d >= n)) { void *r = d; __asm__ volatile("rep movsb" : "+D"(d), "+S"(s), "+c"(n) : : "memory"); return r; }
        V last = LOAD(s + n - 32), l2 = LOAD(s + n - 64), l3 = LOAD(s + n - 96), l4 = LOAD(s + n - 128); char *o = d, *e = d + n;
        for (; n > 128; n -= 128, s += 128, d += 128) { V a = LOAD(s), b = LOAD(s + 32), c = LOAD(s + 64), f = LOAD(s + 96); STORE(d, a); STORE(d + 32, b); STORE(d + 64, c); STORE(d + 96, f); }
        STORE(e - 32, last); STORE(e - 64, l2); STORE(e - 96, l3); STORE(e - 128, l4); return o;
    }
    V first = LOAD(s), f2 = LOAD(s + 32), f3 = LOAD(s + 64), f4 = LOAD(s + 96);
    for (; n > 128; n -= 128) { V a = LOAD(s + n - 32), b = LOAD(s + n - 64), c = LOAD(s + n - 96), f = LOAD(s + n - 128); STORE(d + n - 32, a); STORE(d + n - 64, b); STORE(d + n - 96, c); STORE(d + n - 128, f); }
    STORE(d, first); STORE(d + 32, f2); STORE(d + 64, f3); STORE(d + 96, f4); return d;
}
__attribute__((no_builtin)) void *memcpy(void *restrict d, const void *restrict s, size_t n) { return memmove(d, s, n); }
__attribute__((no_builtin)) void *memset(void *p, int c, size_t n) {
    char *d = p; V v = _mm256_set1_epi8((char)c);
    if (n < 32) { while (n) { d[--n] = (char)c; __asm__ volatile("" : : : "memory"); } return p; }
    if (n >= 4096) { char *q = d; size_t k = n; __asm__ volatile("rep stosb" : "+D"(q), "+c"(k) : "a"(c) : "memory"); return p; }
    for (size_t i = 0; i + 32 <= n; i += 32) STORE(d + i, v);
    STORE(d + n - 32, v); return p;
}
/* Reads whole aligned blocks, which never cross into a page that isn't there. */
__attribute__((no_builtin, no_sanitize("address"))) void *memchr(const void *p, int c, size_t n) {
    if (!n) return 0;
    const char *s = p, *e = (uintptr_t)s + n < (uintptr_t)s ? (const char *)UINTPTR_MAX : s + n; V v = _mm256_set1_epi8((char)c); const char *q = (const char *)((uintptr_t)s & ~(uintptr_t)31);
    uint32_t m = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(_mm256_load_si256((const V *)q), v)) >> (s - q);
    if (m) { s += __builtin_ctz(m); return s < e ? (void *)s : 0; }
    for (q += 32; q < e; q += 32) { m = (uint32_t)_mm256_movemask_epi8(_mm256_cmpeq_epi8(_mm256_load_si256((const V *)q), v)); if (m) { q += __builtin_ctz(m); return q < e ? (void *)q : 0; } }
    return 0;
}
