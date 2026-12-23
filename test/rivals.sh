#!/bin/bash
# Fetches or builds the programs bench.py compares with, in their newest versions, all at once: about two minutes.
# usage (root, throwaway container, after setup.sh): rivals.sh DIR   then bench.py out/curl --rivals DIR
# Each leaves a log in DIR/log. mini-reqwest and mini-hyper are the least a client on those libraries can be.
export DEBIAN_FRONTEND=noninteractive PATH=/root/.cargo/bin:$PATH; O=$(realpath -m "$1"); mkdir -p $O/log $O/src; cd $O/src
apt-get install -y -qq aria2 axel httpie cargo rustc golang-go libssl-dev libnghttp2-dev libpsl-dev zlib1g-dev libbrotli-dev libzstd-dev libidn2-dev pkg-config cmake lzip flex gettext texinfo autopoint libpcre2-dev libmicrohttpd-dev libgnutls28-dev libclang-dev >$O/log/apt 2>&1
f() { curl -fsSL --retry 2 -o "$2" "$1"; }
( f https://curl.se/download/curl-8.24.0.tar.xz curl.txz && mkdir -p curl && tar xJf curl.txz -C curl --strip 1 && cd curl && CFLAGS="-O3 -march=x86-64-v3" ./configure --with-openssl --with-nghttp2 --disable-shared --quiet && make -j6 -s && cp src/curl $O/curl-new ) >$O/log/curl 2>&1 &
( f https://github.com/ducaale/xh/releases/download/v0.26.3/xh-v0.26.3-x86_64-unknown-linux-musl.tar.gz xh.tgz && mkdir -p xh && tar xzf xh.tgz -C xh && cp $(find xh -type f -name xh) $O/xh ) >$O/log/xh 2>&1 &
( f https://github.com/rs/curlie/releases/download/v1.8.2/curlie_1.8.2_linux_amd64.tar.gz curlie.tgz && mkdir -p curlie && tar xzf curlie.tgz -C curlie && cp curlie/curlie $O/curlie ) >$O/log/curlie 2>&1 &
( f https://github.com/Orange-OpenSource/hurl/releases/download/8.1.0/hurl-8.1.0-x86_64-unknown-linux-gnu.tar.gz hurl.tgz && mkdir -p hurl && tar xzf hurl.tgz -C hurl && cp $(find hurl -type f -path '*bin/hurl') $O/hurl ) >$O/log/hurl 2>&1 &
( f https://ftp.gnu.org/gnu/wget/wget2-2.3.0.tar.gz wget2.tgz || f https://github.com/rockdaboot/wget2/releases/download/v2.3.0/wget2-2.3.0.tar.gz wget2.tgz; mkdir -p wget2 && tar xzf wget2.tgz -C wget2 --strip 1 && cd wget2 && CFLAGS="-O3 -march=x86-64-v3" ./configure --quiet --disable-shared --with-ssl=openssl --without-gpgme && make -j4 -s && cp src/wget2 $O/wget2-new ) >$O/log/wget2 2>&1 &
( GOBIN=$O go install github.com/Code-Hex/pget/cmd/pget@latest; GOBIN=$O go install github.com/melbahja/got/cmd/got@latest; GOBIN=$O go install github.com/nojima/httpie-go/cmd/ht@latest ) >$O/log/go 2>&1 &
( curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal && mkdir -p mini/src/bin && cd mini && cat > Cargo.toml <<'T'
[package]
name = "mini"
version = "0.1.0"
edition = "2021"
[dependencies]
reqwest = { version = "0.13", features = ["stream"] }
hyper = { version = "1", features = ["client", "http1"] }
hyper-util = { version = "0.1", features = ["tokio"] }
http-body-util = "0.1"
tokio = { version = "1", features = ["rt", "net", "fs", "io-util", "macros"] }
futures-util = "0.3"
[profile.release]
opt-level = 3
lto = "fat"
codegen-units = 1
panic = "abort"
strip = true
T
cat > src/bin/mini-reqwest.rs <<'T'
// The least a client on reqwest can do: GET a URL, write the body to a file.
use std::io::Write;
#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let a: Vec<String> = std::env::args().collect();
    let mut r = reqwest::get(&a[1]).await?;
    let mut f = std::fs::File::create(&a[2])?;
    while let Some(c) = r.chunk().await? { f.write_all(&c)?; }
    Ok(())
}
T
cat > src/bin/mini-hyper.rs <<'T'
// The least a client on hyper can do: GET an http URL, write the body to a file.
use http_body_util::{BodyExt, Empty};
use hyper::{body::Bytes, Request};
use std::io::Write;
#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let a: Vec<String> = std::env::args().collect();
    let u: hyper::Uri = a[1].parse()?;
    let h = u.host().unwrap().to_string();
    let s = tokio::net::TcpStream::connect((h.as_str(), u.port_u16().unwrap_or(80))).await?;
    let (mut tx, conn) = hyper::client::conn::http1::handshake(hyper_util::rt::TokioIo::new(s)).await?;
    tokio::task::spawn(conn);
    let mut r = tx.send_request(Request::get(u.path()).header("Host", h).body(Empty::<Bytes>::new())?).await?;
    let mut f = std::fs::File::create(&a[2])?;
    while let Some(c) = r.frame().await { if let Some(d) = c?.data_ref() { f.write_all(d)?; } }
    Ok(())
}
T
RUSTFLAGS="-C target-cpu=x86-64-v3" cargo build --release && cp target/release/mini-reqwest target/release/mini-hyper $O/ ) >$O/log/rust 2>&1 &
wait; ls -l "$O"
