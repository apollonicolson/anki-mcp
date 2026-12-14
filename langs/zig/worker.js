// Zig for cards: the compiler and Zig's own tokenizer and formatter, off the page's thread.
// In:  {id, op: "highlight" | "format" | "run", src}
// Out: {id, ...answer}; "run" first posts {id, running: true} when the program itself starts.
import { WASI, PreopenDirectory, OpenFile, File, Directory, ConsoleStdout } from "@bjorn3/browser_wasi_shim";

const enc = new TextEncoder(), dec = new TextDecoder();
const once = f => { let p; return () => p ??= f().catch(e => { p = undefined; throw e }) };

async function get(name) {
  const r = await fetch(new URL(name, self.home || self.location.href));
  if (!r.ok) throw Error(name + ": " + r.status);
  return r.arrayBuffer();
}

// ---- colours and formatting

const classes = [null, "t-kw", "t-str", "t-num", "t-key", "t-cmt", "p0", "t-key", "t-num"]; // zigtool.zig Class

const tool = once(async () => (await WebAssembly.instantiate(await get("_zigtool.wasm"), {})).instance.exports);

async function call(f, src) {
  const z = await tool(), b = enc.encode(src), p = z.alloc(b.length);
  if (!p) throw Error("out of memory");
  new Uint8Array(z.memory.buffer, p, b.length).set(b);
  const n = z[f](p, b.length);
  z.release(p, b.length);
  return { n, b, out: new Uint8Array(z.memory.buffer, z.resultPtr(), Math.abs(n)).slice() };
}

async function highlight(src) {
  const { b, out } = await call("highlight", src), rows = new Uint32Array(out.buffer), spans = [];
  let at = 0;
  const cut = (from, to, c) => { if (to > from) spans.push([classes[c], dec.decode(b.subarray(from, to))]) };
  for (let i = 0; i < rows.length; i += 3) {
    cut(at, rows[i + 1], 0);
    cut(rows[i + 1], rows[i + 2], rows[i]);
    at = rows[i + 2];
  }
  cut(at, b.length, 0);
  return { spans };
}

async function format(src) {
  const { n, out } = await call("format", src), text = dec.decode(out);
  return n < 0 ? { problems: text.trim() } : { code: text.replace(/\n$/, "") };
}

// ---- compile and run

async function gunzip(b) {
  const h = new Uint8Array(b, 0, 2);
  if (h[0] !== 0x1f || h[1] !== 0x8b) return b; // some servers unpack it on the way
  return new Response(new Response(b).body.pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
}

function untar(buf) {
  const root = new Map();
  const str = (o, n) => { const a = new Uint8Array(buf, o, n), e = a.indexOf(0); return dec.decode(e < 0 ? a : a.subarray(0, e)) };
  for (let o = 0; o + 512 <= buf.byteLength;) {
    const prefix = str(o + 345, 155), name = (prefix && prefix + "/") + str(o, 100);
    if (!name) break;
    const size = parseInt(str(o + 124, 12).trim() || "0", 8);
    if (str(o + 156, 1) === "0") {
      const path = name.split("/");
      let dir = root;
      for (const s of path.slice(0, -1)) {
        if (!dir.has(s)) dir.set(s, new Directory(new Map()));
        dir = dir.get(s).contents;
      }
      dir.set(path.at(-1), new File(new Uint8Array(buf, o + 512, size)));
    }
    o += 512 + Math.ceil(size / 512) * 512;
  }
  return root;
}

const compiler = once(async () => {
  const [zig, lib, rt] = await Promise.all([get("_zig.wasm"), get("_zig-lib.gz"), get("_zig-rt.o")]);
  return { zig: await WebAssembly.compile(zig), lib: untar(await gunzip(lib)), rt };
});
const cache = new Map(); // the compiler's cache folder: the second compile is about 6 times faster

function sink(out) {
  const d = new TextDecoder();
  const c = new ConsoleStdout(b => { if (out.text.length < 20000) out.text += d.decode(b, { stream: true }) });
  c.fd_pwrite = () => ({ ret: 70, nwritten: 0 }); // ESPIPE
  return c;
}

async function exec(module, args, dirs) {
  const out = { text: "" };
  const wasi = new WASI(args, [], [new OpenFile(new File([])), sink(out), sink(out), ...dirs], { debug: false });
  const instance = await WebAssembly.instantiate(module, { wasi_snapshot_preview1: wasi.wasiImport });
  try { out.code = wasi.start(instance) }
  catch (e) { out.code = 1; if (!/unreachable/.test(e)) out.text += "\n" + e }
  return out;
}

// No stack trace exists here, so the line that says so is noise.
const tidy = s => s.replace(/^Cannot print stack trace:.*\n?/gm, "").trim();

async function run(src, started) {
  const { zig, lib, rt } = await compiler();
  const cwd = new PreopenDirectory(".", new Map([["main.zig", new File(enc.encode(src))], ["rt.o", new File(rt)]]));
  const built = await exec(zig, ["zig", "build-exe", "main.zig", "rt.o", "-fno-compiler-rt", "-fno-ubsan-rt"],
    [cwd, new PreopenDirectory("/lib", lib), new PreopenDirectory("/cache", cache)]);
  const bin = cwd.dir.contents.get("main.wasm");
  if (built.code || !bin) return { stage: "compile", out: tidy(built.text) };
  const module = await WebAssembly.compile(bin.data);
  started();
  const ran = await exec(module, ["main"], [new PreopenDirectory(".", new Map())]);
  return { stage: "run", exit: ran.code, out: tidy(ran.text) };
}

const ops = { highlight, format, run };
self.onmessage = async ({ data: { id, op, src } }) => {
  try { postMessage({ id, ...await ops[op](src, () => postMessage({ id, running: true })) }) }
  catch (e) { postMessage({ id, failed: String(e && e.message || e) }) }
};
