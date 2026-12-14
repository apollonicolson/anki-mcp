#!/bin/bash
# Build the shared highlighter for code cards into viewer/js/. Needs node.
set -euo pipefail
cd "$(dirname "$0")"
OUT=../../anki_mcp_server/viewer/js
mkdir -p "$OUT"
npm install --no-audit --no-fund --silent
npx esbuild worker.js --bundle --format=iife --minify --outfile="$OUT/_code-worker.js" --log-level=warning \
  --banner:js="/* highlight.js 11.12.0 (BSD-3-Clause, Ivan Sagalaev and others). Source: langs/code */"
ls -l "$OUT/_code-worker.js"
