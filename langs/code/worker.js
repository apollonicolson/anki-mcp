// Colours for languages that have no worker of their own. Same protocol as langs/zig/worker.js, op "highlight" only.
import hljs from "highlight.js/lib/core";
import bash from "highlight.js/lib/languages/bash";
import c from "highlight.js/lib/languages/c";
import cpp from "highlight.js/lib/languages/cpp";
import csharp from "highlight.js/lib/languages/csharp";
import java from "highlight.js/lib/languages/java";
import javascript from "highlight.js/lib/languages/javascript";
import python from "highlight.js/lib/languages/python";
import rust from "highlight.js/lib/languages/rust";
import sql from "highlight.js/lib/languages/sql";
import swift from "highlight.js/lib/languages/swift";

// Python's grammar with Mojo 1.2's words, from Mojo/include/Mojo/MojoParser/TokenKinds.def.
function mojo(h) {
  const words = s => s.split(" "), name = /[A-Za-z_]\w*/;
  const p = python(h);
  return {
    ...p, name: "Mojo", aliases: [],
    keywords: {
      $pattern: /[A-Za-z_]\w*/,
      keyword: words("and as assert break case class comptime continue def del elif else enum except finally fn for from global guard if import in is lambda match nonlocal not or pass raise ref return struct trait try union var while with yield read mut out deinit raises where"),
      literal: words("True False None"),
      type: words("Self Int UInt Int8 Int16 Int32 Int64 UInt8 UInt16 UInt32 UInt64 Float16 Float32 Float64 Bool String StaticString List Dict Set Tuple Optional Pointer UnsafePointer Span SIMD DType Byte Error"),
      built_in: words("print len range abs min max round input open type_of origin_of conforms_to"),
    },
    contains: [
      { match: [/\b(?:struct|trait|enum|union)/, /\s+/, name], scope: { 1: "keyword", 3: "title.class" } },
      { match: [/\b(?:def|fn)/, /\s+/, name], scope: { 1: "keyword", 3: "title.function" } },
      ...p.contains.filter(m => !m.variants?.some(v => Array.isArray(v.match))), // its own def and class rules
    ],
  };
}

for (const [k, f] of Object.entries({ bash, c, cpp, csharp, java, javascript, mojo, python, rust, sql, swift })) hljs.registerLanguage(k, f);

const classes = {
  keyword: "t-kw", "variable.language": "t-kw", string: "t-str", char: "t-str", regexp: "t-str", number: "t-num", literal: "t-num",
  comment: "t-cmt", doctag: "t-cmt", meta: "t-key", built_in: "t-key", type: "t-key", attr: "t-key", "title.class": "t-key", title: "p0",
};
const classOf = scope => { for (let s = scope; s; s = s.replace(/\.?[^.]*$/, "")) if (classes[s]) return classes[s] };

function highlight(src, language) {
  const spans = [];
  const walk = (node, c) => {
    if (typeof node === "string") spans.push([c, node]);
    // Code inside a string ("subst") goes back to plain.
    else for (const child of node.children) walk(child, node.scope === "subst" ? null : classOf(node.scope) ?? c);
  };
  walk(hljs.highlight(src, { language })._emitter.rootNode, null);
  return { spans };
}

self.onmessage = ({ data: { id, op, src, lang } }) => {
  try { postMessage({ id, ...(op === "highlight" ? highlight(src, lang) : { failed: "no " + op + " for " + lang }) }) }
  catch (e) { postMessage({ id, failed: String(e && e.message || e) }) }
};
