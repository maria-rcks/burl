/* What bh and burl need of a TLS library, over AWS-LC. A few functions with plain arguments, so that the
   library's own headers check every number and name here and Blood needs to know none of them.

   Rules, the same for everybody who uses this: TLS 1.2 or 1.3, a fresh key for each connection, sealed
   ciphers only, a certificate that leads to a trusted root and names the host. No SHA-1, no RSA key under
   2048 bits, no fallback to the common name, no renegotiation, no session kept. */
#include <errno.h>
#include <netdb.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <openssl/bio.h>
#include <openssl/ec.h>
#include <openssl/ec_key.h>
#include <openssl/err.h>
#include <openssl/pem.h>
#include <openssl/ssl.h>
#include <openssl/x509v3.h>

/* How a step ended. tls.blood has the same list. */
enum { MOVED = 0, WANTS_READ = 1, WANTS_WRITE = 2, ENDED = 3, CUT = 4, BROKE = 5, REFUSED = 6, WRONG = 7 };

/* The socket, read and written without SIGPIPE. `data` is the descriptor. */
static int sock_new(BIO *b) { BIO_set_init(b, 1); return 1; }
static int sock_read(BIO *b, char *to, int n) {
    ssize_t k; BIO_clear_retry_flags(b);
    do k = recv((int)(intptr_t)BIO_get_data(b), to, (size_t)n, 0); while (k < 0 && errno == EINTR);
    if (k < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) BIO_set_retry_read(b);
    return (int)k;
}
static int sock_write(BIO *b, const char *from, int n) {
    ssize_t k; BIO_clear_retry_flags(b);
    do k = send((int)(intptr_t)BIO_get_data(b), from, (size_t)n, MSG_NOSIGNAL); while (k < 0 && errno == EINTR);
    if (k < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) BIO_set_retry_write(b);
    return (int)k;
}
static long sock_ctrl(BIO *b, int cmd, long x, void *p) { (void)b; (void)x; (void)p; return cmd == BIO_CTRL_FLUSH; }

/* The hash that `cert` was signed over. The library only knows it for signatures with a name of their own;
   PSS has it among its parameters, and SHA-1 when it isn't there. */
static int signed_over(X509 *cert) {
    int nid = X509_get_signature_nid(cert), hash = NID_undef;
    if (nid != NID_rsassaPss) return OBJ_find_sigid_algs(nid, &hash, NULL) ? hash : NID_undef;
    const X509_ALGOR *how; const ASN1_OBJECT *name; int type; const void *value;
    X509_get0_signature(NULL, &how, cert); X509_ALGOR_get0(NULL, &type, &value, how);
    if (type != V_ASN1_SEQUENCE) return NID_undef;
    const uint8_t *p = ASN1_STRING_get0_data(value); RSA_PSS_PARAMS *pss = d2i_RSA_PSS_PARAMS(NULL, &p, ASN1_STRING_length(value));
    if (pss && pss->hashAlgorithm) { X509_ALGOR_get0(&name, NULL, NULL, pss->hashAlgorithm); hash = OBJ_obj2nid(name); }
    RSA_PSS_PARAMS_free(pss); return hash;
}

/* Looks at every certificate of a chain that was found good so far. The library itself still takes SHA-1
   and short keys. The root's own signature proves nothing, so only its key counts. */
static int strong(int ok, X509_STORE_CTX *c) {
    if (!ok) return 0;
    X509 *cert = X509_STORE_CTX_get_current_cert(c); EVP_PKEY *key = cert ? X509_get0_pubkey(cert) : NULL;
    int bits = key ? EVP_PKEY_bits(key) : 0, kind = key ? EVP_PKEY_id(key) : EVP_PKEY_NONE, good = 0;
    if (kind == EVP_PKEY_RSA || kind == EVP_PKEY_RSA_PSS) good = bits >= 2048;
    else if (kind == EVP_PKEY_EC) {
        /* The curves that Go knows, so not secp256k1. */
        const EC_KEY *ec = EVP_PKEY_get0_EC_KEY(key); int curve = ec ? EC_GROUP_get_curve_name(EC_KEY_get0_group(ec)) : NID_undef;
        good = curve == NID_secp224r1 || curve == NID_X9_62_prime256v1 || curve == NID_secp384r1 || curve == NID_secp521r1;
    }
    else good = kind == EVP_PKEY_ED25519;
    if (good && X509_STORE_CTX_get_error_depth(c) + 1 < (int)sk_X509_num(X509_STORE_CTX_get0_chain(c)) && X509_get_signature_nid(cert) != NID_ED25519) {
        int hash = signed_over(cert); good = hash == NID_sha256 || hash == NID_sha384 || hash == NID_sha512;
    }
    if (!good) { X509_STORE_CTX_set_error(c, X509_V_ERR_CERT_REJECTED); return 0; }
    /* How many authorities may stand between this one and the leaf. The library asks that of all but the
       root. Every one between counts, as in Go. */
    int depth = X509_STORE_CTX_get_error_depth(c); long most = X509_get_pathlen(cert);
    if (depth > 0 && most >= 0 && depth - 1 > most) { X509_STORE_CTX_set_error(c, X509_V_ERR_PATH_LENGTH_EXCEEDED); return 0; }
    return 1;
}

/* A context that trusts the certificates in `folder`, whose files are named by hash; only the one that a
   server's chain leads to is read. Empty for none yet, see `bh_tls_trust`. `offer` is ALPN's list.
   Text ends with a zero byte that its length counts, here and below. */
void *bh_tls_context(const char *folder, size_t f, const uint8_t *offer, size_t n) {
    static const uint16_t signs[] = {SSL_SIGN_ECDSA_SECP256R1_SHA256, SSL_SIGN_RSA_PSS_RSAE_SHA256, SSL_SIGN_RSA_PKCS1_SHA256, SSL_SIGN_ECDSA_SECP384R1_SHA384, SSL_SIGN_RSA_PSS_RSAE_SHA384, SSL_SIGN_RSA_PKCS1_SHA384, SSL_SIGN_RSA_PSS_RSAE_SHA512, SSL_SIGN_RSA_PKCS1_SHA512, SSL_SIGN_ED25519};
    SSL_CTX *c = SSL_CTX_new(TLS_client_method());
    if (!c) return NULL;
    if (!SSL_CTX_set_min_proto_version(c, TLS1_2_VERSION)
        || !SSL_CTX_set_strict_cipher_list(c, "ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305")
        || !SSL_CTX_set1_groups_list(c, "X25519:P-256:P-384")
        || !SSL_CTX_set_verify_algorithm_prefs(c, signs, sizeof signs / sizeof *signs)
        || (n && SSL_CTX_set_alpn_protos(c, offer, (unsigned)n))
        || (f > 1 && !SSL_CTX_load_verify_locations(c, NULL, folder))) { SSL_CTX_free(c); return NULL; }
    SSL_CTX_set_read_ahead(c, 1);
    SSL_CTX_set_session_cache_mode(c, SSL_SESS_CACHE_OFF);
    SSL_CTX_set_mode(c, SSL_MODE_RELEASE_BUFFERS | SSL_MODE_ACCEPT_MOVING_WRITE_BUFFER);
    SSL_CTX_set_verify(c, SSL_VERIFY_PEER, strong);
    return c;
}

/* Trusts every certificate of a PEM bundle and says how many there were. */
int bh_tls_trust(void *ctx, const uint8_t *pem, size_t n) {
    BIO *b = BIO_new_mem_buf(pem, (int)n); int k = 0; X509 *x;
    while (b && (x = PEM_read_bio_X509(b, NULL, NULL, NULL))) { k += X509_STORE_add_cert(SSL_CTX_get_cert_store(ctx), x); X509_free(x); }
    BIO_free(b); ERR_clear_error(); return k;
}
void bh_tls_forget(void *ctx) { SSL_CTX_free(ctx); }

/* A session over the socket `fd`, which stays the caller's and may still be connecting. `address` when `host` is one. */
void *bh_tls_open(void *ctx, const char *host, size_t n, int address, int fd) {
    static BIO_METHOD *m;
    if (!m) {
        if (!(m = BIO_meth_new(BIO_TYPE_SOURCE_SINK, "socket"))) return NULL;
        BIO_meth_set_create(m, sock_new); BIO_meth_set_read(m, sock_read); BIO_meth_set_write(m, sock_write); BIO_meth_set_ctrl(m, sock_ctrl);
    }
    SSL *s = SSL_new(ctx); BIO *b = s ? BIO_new(m) : NULL;
    if (!b) { SSL_free(s); return NULL; }
    /* The handshake's last message and the first request go out one after the other. */
    int on = 1; setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &on, sizeof on);
    BIO_set_data(b, (void *)(intptr_t)fd); SSL_set_bio(s, b, b); SSL_set_connect_state(s);
    X509_VERIFY_PARAM *p = SSL_get0_param(s);
    X509_VERIFY_PARAM_set_hostflags(p, X509_CHECK_FLAG_NO_PARTIAL_WILDCARDS | X509_CHECK_FLAG_NEVER_CHECK_SUBJECT);
    if (n < 2 || (address ? !X509_VERIFY_PARAM_set1_ip_asc(p, host) : !X509_VERIFY_PARAM_set1_host(p, host, n - 1) || !SSL_set_tlsext_host_name(s, host))) { SSL_free(s); return NULL; }
    return s;
}

/* Whether a certificate was looked at and refused. Before that the library's verdict is an "invalid call". */
static int refused(const SSL *s) { long v = SSL_get_verify_result(s); return v != X509_V_OK && v != X509_V_ERR_INVALID_CALL; }

static int ended(SSL *s, int r) {
    int saved = errno;
    switch (SSL_get_error(s, r)) {
    case SSL_ERROR_WANT_READ: return WANTS_READ;
    case SSL_ERROR_WANT_WRITE: return WANTS_WRITE;
    case SSL_ERROR_ZERO_RETURN: return ENDED;
    case SSL_ERROR_SYSCALL: errno = saved; return r == 0 || !saved ? CUT : BROKE;
    }
    return refused(s) ? REFUSED : WRONG;
}
int bh_tls_shake(void *s) { ERR_clear_error(); errno = 0; int r = SSL_do_handshake(s); return r == 1 ? MOVED : ended(s, r); }
/* How much is read from the socket at once, from the next empty buffer on. */
void bh_tls_gulp(void *s, uint64_t n) { SSL_set_default_read_buffer_len(s, (size_t)n); }
int bh_tls_read(void *s, uint8_t *to, size_t n, size_t *got) {
    ERR_clear_error(); errno = 0; int r = SSL_read(s, to, n > 1 << 30 ? 1 << 30 : (int)n);
    *got = r > 0 ? (size_t)r : 0; return r > 0 ? MOVED : ended(s, r);
}
int bh_tls_write(void *s, const uint8_t *from, size_t n, size_t *put) {
    ERR_clear_error(); errno = 0; int r = SSL_write(s, from, n > 1 << 30 ? 1 << 30 : (int)n);
    *put = r > 0 ? (size_t)r : 0; return r > 0 ? MOVED : ended(s, r);
}

/* What went wrong with the last step: the rule a certificate broke, or the library's reason. */
size_t bh_tls_why(void *s, char *to, size_t n) {
    uint32_t e = ERR_peek_last_error();
    const char *w = refused(s) ? X509_verify_cert_error_string(SSL_get_verify_result(s)) : e ? ERR_reason_error_string(e) : NULL;
    size_t k = w ? strlen(w) : 0; if (k > n) k = n;
    if (k) memcpy(to, w, k);
    return k;
}
size_t bh_tls_protocol(void *s, uint8_t *to, size_t n) {
    const uint8_t *p; unsigned k; SSL_get0_alpn_selected(s, &p, &k);
    if (k > n) return 0;
    if (k) memcpy(to, p, k);
    return k;
}
/* Whether the session speaks TLS 1.2 and not 1.3. For burl. */
int bh_tls_older(void *s) { return SSL_version(s) == TLS1_2_VERSION; }
/* Says goodbye if the socket takes it at once, and lets go of everything but the socket. */
void bh_tls_close(void *s, int polite) { if (polite) { SSL_shutdown(s); ERR_clear_error(); } SSL_free(s); }

/* Waits until the socket can be read, or written too when `write`. 0 when `ms` have passed. */
int bh_tls_wait(int fd, int write, int ms) {
    struct pollfd p = {fd, (short)(POLLIN | (write ? POLLOUT : 0)), 0}; int r = poll(&p, 1, ms);
    return r < 0 && errno == EINTR ? 1 : r;
}
/* The IPv4 addresses of a name, each with a line's end. From the hosts file, else from the servers in
   resolv.conf, as gh does it. */
size_t bh_tls_lookup(const char *host, size_t h, char *to, size_t n) {
    struct addrinfo want = {.ai_family = AF_INET, .ai_socktype = SOCK_STREAM}, *all; size_t k = 0;
    if (h < 2 || getaddrinfo(host, NULL, &want, &all)) return 0;
    for (struct addrinfo *a = all; a && k + 17 <= n; a = a->ai_next) {
        const uint8_t *d = (const uint8_t *)&((struct sockaddr_in *)(void *)a->ai_addr)->sin_addr;
        k += (size_t)snprintf(to + k, n - k, "%d.%d.%d.%d\n", d[0], d[1], d[2], d[3]);
    }
    freeaddrinfo(all); return k;
}
/* For whoever has to know what is in a file without running it. The linker may not drop it. */
#ifndef MUSL
#define MUSL "none"
#endif
#ifdef __ELF__
__attribute__((used, retain))
#else
__attribute__((used))
#endif
static const char built_with[] = "built with AWS-LC " AWSLC_VERSION_NUMBER_STRING " " COMMIT ", musl " MUSL;
/* The library that is really inside. */
size_t bh_tls_version(char *to, size_t n) {
    static const char v[] = AWSLC_VERSION_NAME " " AWSLC_VERSION_NUMBER_STRING; size_t k = sizeof v - 1;
    if (k > n) return 0;
    memcpy(to, v, k); return k;
}
