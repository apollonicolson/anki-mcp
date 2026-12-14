// GNU Emacs for cards. Same protocol as langs/zig/worker.js, plus op "keys": {text, mode, keys}.
import "./.src/emacs-eval-core.js"; // WasmacsEvalService, WasmacsEvalFiles
import service from "./.src/wasmacs-eval-service.el";
import card from "./card.el";
import index from "./.src/temacs.core.files.json";

async function get(name) {
  const r = await fetch(new URL(name, self.home || self.location.href));
  if (!r.ok) throw Error(name + ": " + r.status);
  const b = await r.arrayBuffer(), h = new Uint8Array(b, 0, 2);
  if (h[0] !== 0x1f || h[1] !== 0x8b) return new Uint8Array(b); // some servers unpack it on the way
  return new Uint8Array(await new Response(new Response(b).body.pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
}

let emacs;
const start = () => emacs ??= (async () => {
  const [wasmBinary, pdmp, lisp] = await Promise.all([get("_emacs.wasm.gz"), get("_emacs.pdmp.gz"), get("_emacs-lisp.gz")]);
  self.__wasmacsTerminalOutputBytes = [];
  self.__wasmacsTerminalInputBytes = [];
  await new Promise((resolve, reject) => {
    self.Module = {
      noInitialRun: true, thisProgram: "/temacs", wasmBinary,
      getPreloadedPackage: () => new ArrayBuffer(0), // every file empty; installFiles gives them their contents
      printErr() {}, onAbort: e => reject(Error(e)), onRuntimeInitialized: resolve,
      preRun: [() => Object.assign(ENV, { HOME: "/home/user", USER: "user", LANG: "C", LC_ALL: "C" })],
    };
    importScripts(new URL("_emacs.js", self.home || self.location.href).href);
  });
  const { FS } = self.Module;
  WasmacsEvalFiles.installFiles({ FS, index, read: WasmacsEvalFiles.containerReader(index.container, (_, from, to) => lisp.subarray(from, to)) });
  for (const d of ["/tmp", "/home", "/home/user"]) try { FS.mkdir(d) } catch {}
  FS.writeFile("/temacs", new Uint8Array([0]));
  FS.chmod("/temacs", 0o755);
  FS.createDataFile("/", "bootstrap-emacs.pdmp", pdmp, true, true, true);
  const s = WasmacsEvalService.create({ Module: self.Module, lisp: service });
  s.start();
  const loaded = s.eval(card, { format: "lisp" });
  if (!loaded.ok) throw Error(loaded.error.message);
  return s;
})();

const call = async (name, ...args) => {
  const r = (await start()).call(name, args);
  if (!r.ok) throw Error(r.error.message);
  return r;
};

const ops = {
  async run({ src }, started) {
    await start();
    started();
    const { value, output } = await call("card-eval", src), one = value.length === 1;
    const out = value.map(({ form, value: v, error }) => (one ? "" : form + "\n") + (error ? ";; " + error : ";;=> " + v));
    return { stage: "run", exit: value.some(x => x.error) ? 1 : 0, out: (output.trim() ? output.trim() + "\n" : "") + out.join("\n\n") };
  },
  format: async ({ src }) => (await call("card-indent", src)).value,
  keys: async ({ text, mode, keys }, started) => { await start(); started(); return (await call("card-keys", text, mode || null, keys)).value },
};
self.onmessage = async ({ data }) => {
  const { id, op } = data;
  try { postMessage({ id, ...await ops[op](data, () => postMessage({ id, running: true })) }) }
  catch (e) { postMessage({ id, failed: String(e && e.message || e) }) }
};
