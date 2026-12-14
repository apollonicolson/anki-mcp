# Let note types run Clojure: add the loader for _clj-card.js and the code colours.
# params: types [names], fields {nid: {field: text}} (optional), jvm_only [note ids] (tagged clj::jvm-only: no Run button, the JVM answers differently)
# Safe to repeat. A card without <pre class="clj"> or <script type="text/clojure"> never loads the runtime.
import re
LOADER = ('<script>(function(){if(!document.querySelector(\'pre.clj,pre.code[data-lang],pre.keys,.clj-drill,script[type="text/clojure"]\'))return;'
          'if(window.CljCard)return CljCard.run();if(window.CljWait)return;window.CljWait=1;'
          'var s=document.createElement("script");s.onerror=function(){window.CljWait=0};'
          's.src="_clj-card.js";document.head.appendChild(s)})()</script>')
CSS = """
/* clj: code colours and the Run button */
.t-str { color: #0a3069; } .t-cmt { color: #6e7781; } .t-kw { color: #cf222e; } .t-key { color: #953800; } .t-num { color: #0550ae; }
.p0 { color: #7d4dff; } .p1 { color: #1a7f37; } .p2 { color: #bf3989; } .p3 { color: #9a6700; } .p4 { color: #0969da; } .p5 { color: #cf222e; }
.nightMode .t-str, .night_mode .t-str { color: #a5d6ff; } .nightMode .t-cmt, .night_mode .t-cmt { color: #8b949e; }
.nightMode .t-kw, .night_mode .t-kw { color: #ff7b72; } .nightMode .t-key, .night_mode .t-key { color: #ffa657; } .nightMode .t-num, .night_mode .t-num { color: #79c0ff; }
.nightMode .p0, .night_mode .p0 { color: #d2a8ff; } .nightMode .p1, .night_mode .p1 { color: #7ee787; } .nightMode .p2, .night_mode .p2 { color: #ff9bce; }
.nightMode .p3, .night_mode .p3 { color: #e3b341; } .nightMode .p4, .night_mode .p4 { color: #79c0ff; } .nightMode .p5, .night_mode .p5 { color: #ff7b72; }
"""
RUN_CSS = """
/* clj-run */
textarea.clj { font: 15px/1.5 ui-monospace, Menlo, monospace; color: inherit; background: rgba(127,127,127,.10); border: 0; border-radius: 6px; padding: .7em .9em; }
.clj-run { font: inherit; font-size: .8em; color: inherit; background: rgba(127,127,127,.18); border: 0; border-radius: 6px; padding: .4em 1.1em; cursor: pointer; }
.clj-live { margin-left: 1em; opacity: .6; font-size: .8em; }
.clj-error { color: #cf222e; } .nightMode .clj-error, .night_mode .clj-error { color: #ff7b72; }
"""
NARROW = "\n/* clj-narrow */\npre.clj[data-try] { display: none; }\n@media (max-width: 600px) { .card pre.clj { white-space: pre-wrap; overflow-wrap: anywhere; } }\n"
DRILL = """
/* clj-drill: hidden for a second, so the fixed example shows only if the runtime does not load */
.clj-drill:not([data-done]), .clj-drill-answer:not([data-done]) { animation: clj-wait 0s 1s both; }
@keyframes clj-wait { from { visibility: hidden; } to { visibility: visible; } }
.clj-show { font-size: 1.35em; margin: .7em 0; } .clj-why { opacity: .75; } .clj-more { margin: 1.4em 0; }
.clj-why, .clj-more, .clj-run { font-weight: normal; }
/* clj-drill end */
"""
CODE = """
/* code: other languages */
pre.code { font: 15px/1.5 ui-monospace, Menlo, monospace; text-align: left; white-space: pre-wrap; overflow-wrap: anywhere; background: rgba(127,127,127,.10); border-radius: 6px; padding: .7em .9em; }
pre.code.clj-result { white-space: pre; overflow-x: auto; }
@media (max-width: 600px) { pre.code, textarea.clj { font-size: 13px; } }
.code-problems { font: 13px/1.5 ui-monospace, Menlo, monospace; text-align: left; white-space: pre-wrap; margin: .4em 0; }
.clj-run + .clj-run { margin-left: .5em; } .clj-run:disabled { opacity: .6; }
pre.keys { text-align: left; }
.cursor { background: #e3b341; color: #000; } .region { background: rgba(80,140,255,.35); }
.keys-card { text-align: left; } .keys-card .keys-buffer { margin: .4em 0; min-height: 1.5em; }
.keys-label, .keys-ran { font-size: .75em; opacity: .7; } .keys-ran { white-space: pre; font-family: ui-monospace, Menlo, monospace; }
.keys-pressed { width: 100%; box-sizing: border-box; font: 15px/1.5 ui-monospace, Menlo, monospace; color: inherit; background: none; border: 0; border-bottom: 2px solid rgba(127,127,127,.4); border-radius: 0; padding: .4em .2em; margin: .5em 0; }
.keys-done { color: #1a7f37; font-weight: bold; } .nightMode .keys-done, .night_mode .keys-done { color: #7ee787; } .keys-ran { color: initial; color: inherit; font-weight: normal; }
.keys-board div { display: flex; gap: 4px; margin: 4px 0; } .key { flex: 1; min-width: 0; font: 14px ui-monospace, Menlo, monospace; color: inherit; background: rgba(127,127,127,.18); border: 0; border-radius: 5px; padding: .6em 0; cursor: pointer; }
.key-on { background: #0969da; color: #fff; }
@media (hover: hover) and (pointer: fine) { .keys-board div:not(:last-child) { display: none; } .keys-board .key { flex: none; padding: .4em 1em; } }
/* code end */
"""
done = []
for name in params["types"]:
    m = col.models.by_name(name)
    for t in m["tmpls"]:
        for side in ("qfmt", "afmt"):
            s = t[side]
            if name == "CLJ Eval":
                s = re.sub(r"<script>\s*\(function \(\) \{\s*var SPECIAL.*?</script>", "", s, flags=re.S)
            if side == "afmt" and name == "CLJ Eval":
                # The printed output repeats the code, so the code itself is only a "Try it" button below it.
                s = re.sub(r'<pre class="clj"( data-\w+="{{Tags}}")?>{{Code}}</pre>\s*', "", s)
                s = s.replace('<pre class="clj">{{Output}}</pre>', '<pre class="clj">{{Output}}</pre>\n<pre class="clj" data-try="{{Tags}}">{{Code}}</pre>')
            s = re.sub(r"<script>\(function\(\)\{if\(!document\.querySelector\('pre\.clj.*?</script>", "", s, flags=re.S)
            s = s.rstrip() + "\n" + LOADER
            t[side] = s
    if ".t-str" not in m["css"]:
        m["css"] += CSS
    if "clj-run" not in m["css"]:
        m["css"] += RUN_CSS
    elif "clj-live" not in m["css"]:
        m["css"] += "\n.clj-live { margin-left: 1em; opacity: .6; font-size: .8em; }\n"
    if "clj-narrow" not in m["css"]:
        m["css"] += NARROW
    m["css"] = re.sub(r"\n/\* clj-drill: .*?(/\* clj-drill end \*/|\Z)\n?", "", m["css"], flags=re.S) + DRILL
    m["css"] = re.sub(r"\n/\* code: .*?/\* code end \*/\n?", "", m["css"], flags=re.S) + CODE
    col.models.update_dict(m)
    done.append(name)
jvm = params.get("jvm_only", [])
if jvm:
    col.tags.bulk_add(jvm, "clj::jvm-only")
for i, fs in params.get("fields", {}).items():
    n = col.get_note(int(i))
    for k, v in fs.items():
        n[k] = v
    col.update_note(n)
result = {"types": done, "jvm_only": len(jvm)}
