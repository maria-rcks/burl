<picture>
  <source media="(prefers-color-scheme: dark)" srcset="logo/wordmark-dark.svg">
  <img src="logo/wordmark-light.svg" alt="burl" height="56">
</picture>

`curl` for everyday downloads, written in [Blood](https://blood-lang.org): the same output, files, errors and exit codes, in less time. Everything but plain GET and HEAD calls goes to the original.

Early work: try it beside curl before you rely on it.

## How much faster

<!-- picture -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/numbers-dark.svg">
  <img src="docs/numbers-light.svg" alt="Small file, http: burl 0.5 ms, bare hyper 0.9 ms, wget 1.7 ms, httpie-go 1.8 ms, wget2 1.8 ms, got 2.6 ms, curl 8.24 2.9 ms, curl 3.7 ms. Small file, https: burl 1.3 ms, httpie-go 8.2 ms, curl 8.24 8.4 ms, wget2 8.9 ms, got 9.2 ms, curl 9.8 ms, pget 10.0 ms, curlie 11.0 ms. 5 MB to disk, https: burl 3.7 ms, httpie-go 11.6 ms, curl 8.24 11.7 ms, got 12.3 ms, wget2 13.4 ms, curl 13.6 ms, pget 13.8 ms, curlie 14.7 ms. 300 MB to disk, http: burl 47 ms, bare hyper 50 ms, bare reqwest 54 ms, xh 76 ms, wget2 85 ms, wget 101 ms, curl 8.24 146 ms, curl 150 ms. 300 MB, https: wget2 113 ms, burl 119 ms, curl 8.24 137 ms, curlie 142 ms, curl 143 ms, bare reqwest 158 ms, httpie-go 171 ms, wget 193 ms. Memory, https: burl 3.4 MB, bare reqwest 6.3 MB, xh 8.3 MB, wget 10.4 MB, wget2 11.4 MB, axel 11.4 MB, curl 8.24 11.8 MB, curl 15.5 MB." width="760">
</picture>

Best in 13 of 19 tests, tied in 3, behind in 3. "Bare hyper" and "bare reqwest" are the smallest clients one can write on those two Rust libraries. [All numbers](docs/numbers.md)
<!-- end picture -->

## Build

```sh
./build.sh            # needs Blood 0.0.20, clang 16 or newer, lld, cmake, ninja, make and g++; makes out/curl
```

Put it on your `PATH` before the original, which has to stay. TLS is built in, so [a security fix there needs a new build](docs/guide.md#what-it-answers-itself).

[In detail](docs/guide.md)

## License

[MIT](LICENSE). burl follows curl's source closely; see [THIRD-PARTY.md](THIRD-PARTY.md) for its license and [ORIGINS.md](ORIGINS.md) for what was read.
