<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="burl" height="56">
</picture>

`curl` for everyday downloads, written in [Blood](https://blood-lang.org): the same output, files, errors and exit codes, in less time. It handles plain GET and HEAD calls and can hand other calls to the original.

Early work: try it beside curl before you rely on it.

## How much faster

<!-- picture -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Small file, http: burl 3.7 ms, bare hyper 6.0 ms, wget 8.6 ms, wget2 8.7 ms, httpie-go 9.2 ms, bare reqwest 13.3 ms, curl 8.24 13.6 ms, curl 15.6 ms. Small file, https: burl 7.2 ms, curl 8.24 29 ms, wget2 30 ms, curl 32 ms, httpie-go 37 ms, hurl 39 ms, aria2 40 ms, got 44 ms. 5 MB to disk, https: burl 5.9 ms, curl 8.24 16.9 ms, httpie-go 20 ms, wget2 21 ms, got 21 ms, curl 21 ms, pget 22 ms, curlie 23 ms. 300 MB to disk, http: burl 71 ms, bare hyper 83 ms, bare reqwest 89 ms, wget2 107 ms, xh 115 ms, wget 125 ms, curl 8.24 147 ms, curl 161 ms. 300 MB, https: burl 180 ms, curl 8.24 207 ms, curlie 215 ms, curl 220 ms, wget2 228 ms, bare reqwest 291 ms, wget 303 ms, xh 344 ms. Memory, https: burl 2.6 MB, bare reqwest 6.7 MB, xh 8.3 MB, wget 10.8 MB, wget2 11.5 MB, axel 11.5 MB, curl 8.24 12.0 MB, curl 16.0 MB." width="760">
</picture>

Best in 17 of 19 tests, tied in 1, behind in 1. "Bare hyper" and "bare reqwest" are the smallest clients one can write on those two Rust libraries. [All numbers](docs/numbers.md)
<!-- end picture -->

## Build

```sh
./build.sh            # needs Blood 0.0.22, clang 16 or newer, lld, cmake, ninja, make and g++; makes out/curl
```

Put it on your `PATH` before the original for fallback. To run without curl, set `BURL_ORIGINAL=none`. Unsupported calls then exit with 127. TLS is built in, so [a security fix there needs a new build](docs/guide.md#what-it-answers-itself).

[In detail](docs/guide.md)

## License

[MIT](LICENSE). burl follows curl's source closely; see [THIRD-PARTY.md](THIRD-PARTY.md) for its license and [ORIGINS.md](ORIGINS.md) for what was read.
