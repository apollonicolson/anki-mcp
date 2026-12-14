#!/bin/bash
# Put GNU Emacs 30.2 as WebAssembly, from a pinned commit of wasmacs, into viewer/js/. Needs node, curl.
# Emacs is GPLv3 and wasmacs MIT; the source of this build is the release sources-2026-11-16 of that repository.
set -euo pipefail
cd "$(dirname "$0")"
OUT=../../anki_mcp_server/viewer/js
COMMIT=$(cat COMMIT)
RAW=https://raw.githubusercontent.com/modeverv/wasmacs/$COMMIT
mkdir -p "$OUT" .src
for f in docs/artifacts/emacs-browser-atomics-pdump/{temacs.wasm,temacs.js,bootstrap-emacs.pdmp,temacs.core.data,temacs.core.files.json} \
         src/wasm/src/{emacs-eval-core.js,wasmacs-eval-service.el}; do
  [ -f ".src/$(basename $f)" ] || curl -sfL "$RAW/$f" -o ".src/$(basename $f)"
done
(cd .src && shasum -a 256 -c ../SHA256SUMS)
gzip -9nc .src/temacs.wasm > "$OUT/_emacs.wasm.gz"
gzip -9nc .src/bootstrap-emacs.pdmp > "$OUT/_emacs.pdmp.gz"
gzip -9nc .src/temacs.core.data > "$OUT/_emacs-lisp.gz"
cp .src/temacs.js "$OUT/_emacs.js"
npm install --no-audit --no-fund --silent
npx esbuild worker.js --bundle --format=iife --minify --outfile="$OUT/_elisp-worker.js" --log-level=warning \
  --loader:.el=text --banner:js="/* GNU Emacs 30.2 (GPLv3) through wasmacs (MIT, modeverv) $COMMIT. Source: langs/elisp */"
ls -l "$OUT"/_e*
