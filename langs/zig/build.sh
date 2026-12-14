#!/bin/bash
# Build the files a Zig card needs into viewer/js/, from source. Needs zig 0.17.0, node, git.
# The compiler takes a few minutes, so it is kept in .src/ and reused.
set -euo pipefail
cd "$(dirname "$0")"
OUT=../../anki_mcp_server/viewer/js
VERSION=0.17.0 COMMIT=7647adab80dd088f4de3610fd245915a912eb6ad
[ "$(zig version)" = "$VERSION" ] || { echo "needs zig $VERSION"; exit 1; }
mkdir -p "$OUT" .src

if [ ! -f .src/out/bin/zig.wasm ]; then
  [ -d .src/zig ] || git -c advice.detachedHead=false clone -q --depth 1 --branch $VERSION https://codeberg.org/ziglang/zig.git .src/zig
  [ "$(git -C .src/zig rev-parse HEAD)" = $COMMIT ] || { echo "tag $VERSION is not $COMMIT"; exit 1; }
  (cd .src/zig && zig build -Dtarget=wasm32-wasi -Doptimize=ReleaseSmall -Dno-lib -Ddev=wasm -Dversion-string=$VERSION --prefix ../out)
fi
cp .src/out/bin/zig.wasm "$OUT/_zig.wasm"
(cd .src/zig/lib && COPYFILE_DISABLE=1 tar --format ustar -cf - std) | gzip -9n > "$OUT/_zig-lib.gz"
zig build-obj .src/zig/lib/compiler_rt.zig -target wasm32-wasi -O ReleaseSmall -fstrip -femit-bin=.src/rt.o
cp .src/rt.o "$OUT/_zig-rt.o"
zig build-exe zigtool.zig -target wasm32-freestanding -fno-entry -rdynamic -O ReleaseSmall -fstrip -femit-bin=.src/zigtool.wasm
cp .src/zigtool.wasm "$OUT/_zigtool.wasm"

npm install --no-audit --no-fund --silent
npx esbuild worker.js --bundle --format=iife --minify --outfile="$OUT/_zig-worker.js" --log-level=warning \
  --banner:js="/* Zig (MIT, Zig contributors); browser_wasi_shim (MIT or Apache-2.0, bjorn3). Source: langs/zig */"
ls -l "$OUT"/_zig*
