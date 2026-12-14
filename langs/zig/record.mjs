// What native Zig prints for each card's code, and whether the card's compiler agrees.
// node record.mjs sources.json   {name: source}  ->  {name: {stage, out, exit, by}}; differences go to stderr.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { Worker } from "node:worker_threads";

const js = path.resolve(import.meta.dirname, "../../anki_mcp_server/viewer/js");
const version = spawnSync("zig", ["version"], { encoding: "utf8" }).stdout.trim();

function native(src) {
  const dir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "zig-card-")));
  try {
    fs.writeFileSync(path.join(dir, "main.zig"), src);
    const zig = (...a) => spawnSync(a[0], a.slice(1), { cwd: dir, encoding: "utf8", timeout: 60000 });
    const built = zig("zig", "build-exe", "main.zig");
    const clean = s => s.replaceAll(dir + "/", "").replace(/\/\S*\/lib\/zig\/std\//g, "/lib/std/");
    if (built.status) return { stage: "compile", out: clean(built.stderr).trim() };
    const ran = zig("./main");
    // Keep the panic and the lines in the card's own code; drop thread ids, addresses and std frames.
    let out = clean(ran.stdout + ran.stderr).replace(/^thread \d+ panic/gm, "panic")
      .replace(/^(main\.zig:\d+:\d+): 0x[0-9a-f]+ in (\S+) \(\S+\)$/gm, "$1: in $2")
      .replace(/^(\/|\?\?\?).*: 0x[0-9a-f]+ in .*\n(.*\n.*\^.*\n?)?/gm, "");
    return { stage: "run", out: out.trim(), exit: ran.status ?? 1 };
  } finally { fs.rmSync(dir, { recursive: true }) }
}

// The worker file itself, given the few browser names it uses.
const shim = `const {parentPort,workerData}=require("worker_threads"),fs=require("fs");globalThis.self=globalThis;
self.location={href:"file://"+workerData+"/_zig-worker.js"};globalThis.fetch=async u=>new Response(fs.readFileSync(new URL(u)));
globalThis.postMessage=m=>parentPort.postMessage(m);parentPort.on("message",data=>self.onmessage({data}));
(0,eval)(fs.readFileSync(workerData+"/_zig-worker.js","utf8"))`;
const worker = new Worker(shim, { eval: true, workerData: js });
let n = 0;
export const ask = (op, src) => new Promise(done => {
  const id = ++n, f = m => { if (m.id === id && !m.running) { worker.off("message", f); done(m) } };
  worker.on("message", f);
  worker.postMessage({ id, op, src });
});

const first = r => r.stage + ": " + (r.stage === "compile" || r.exit ? r.out.split("\n")[0] : r.out);
const sources = JSON.parse(fs.readFileSync(process.argv[2], "utf8")), result = {};
for (const [name, src] of Object.entries(sources)) {
  const a = native(src), b = await ask("run", src);
  if (b.failed) console.error(name, "FAILED in the card's compiler:", b.failed);
  else if (first(a) !== first(b)) console.error(`${name} differs\n  native: ${first(a)}\n  card:   ${first(b)}`);
  result[name] = { ...a, by: `recorded with Zig ${version}` };
}
console.log(JSON.stringify(result, null, 1));
await worker.terminate();
