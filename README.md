<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="burl" height="56">
</picture>

burl handles common HTTP and HTTPS downloads in [Blood](https://blood-lang.org). It uses the installed curl for requests outside its GET and HEAD support, including POST.

Early work: try it beside curl before you rely on it.

## Download benchmarks

Median of 25 rounds on a four-core Ubuntu VM. Shorter bars are better. Each panel uses its own scale.

<!-- picture -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Small file, http: burl 0.7 ms, wget 2.1 ms, wget2 4.0 ms, curl 4.4 ms, aria2 12.7 ms, axel 102 ms. Small file, https: burl 2.1 ms, wget2 12.1 ms, aria2 13.9 ms, wget 19.0 ms, curl 23 ms, axel 119 ms. 5 MB to disk, https: burl 5.9 ms, wget2 19.0 ms, wget 25 ms, aria2 28 ms, curl 31 ms, axel 357 ms. 300 MiB to disk, http: wget2 85 ms, wget 101 ms, curl 112 ms, burl 114 ms, aria2 240 ms, axel 288 ms. 300 MiB, https: burl 129 ms, wget2 155 ms, curl 205 ms, wget 285 ms, aria2 434 ms, axel 939 ms. Memory, https: burl 3.7 MiB, wget 9.5 MiB, axel 9.7 MiB, wget2 12.8 MiB, curl 13.7 MiB, aria2 18.6 MiB." width="760">
</picture>

Best in 16 of 19 tests, tied in 1, behind in 2. [All measurements and limitations](docs/numbers.md)
<!-- end picture -->

Wget2 wrote a new 300 MiB file over HTTP faster. Axel printed its version faster after a library update invalidated burl’s cache. Refreshing the cache with `./check-version.sh out/curl` cut that check from 5.05 ms to 0.47 ms. The [curl-only run](docs/numbers.md#curl-only-run) also measures the cost of handing requests back to curl.

## Build

```sh
./build.sh            # needs Blood 0.0.22, clang 16 or newer, lld, cmake, ninja, make and g++; makes out/curl
```

Put it on your `PATH` before the original, which has to stay. TLS is built in, so [a security fix there needs a new build](docs/guide.md#what-it-answers-itself).

[In detail](docs/guide.md)

## License

[MIT](LICENSE). burl follows curl's source closely; see [THIRD-PARTY.md](THIRD-PARTY.md) for its license and [ORIGINS.md](ORIGINS.md) for what was read.
