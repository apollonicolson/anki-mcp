# Store the JVM's answers (cljs/record.clj) on their notes, hidden at the end of a field.
# params: file (JSON {nid: [{form, value, out, error, varies}]}), field. Safe to repeat.
import html, json, re
done = 0
for nid, steps in json.load(open(params["file"])).items():
    n = col.get_note(int(nid))
    text = re.sub(r'<span class="clj-jvm"[^>]*></span>', "", n[params["field"]])
    data = html.escape(json.dumps(steps, ensure_ascii=False, separators=(",", ":")), quote=True)
    n[params["field"]] = text + f'<span class="clj-jvm" hidden="" data-jvm="{data}"></span>'
    col.update_note(n)
    done += 1
result = {"notes": done}
