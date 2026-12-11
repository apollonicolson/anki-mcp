# Batch 019: re-align Der Weg zu Christus backs (Back, Source) from a {WZC ref: [back, source]} map.
# Renders changed notes before and after to params["render_out"].
import json
V = json.load(open(params["path"]))
nids = col.find_notes('"deck:1 Devotion::German::Der Weg zu Christus" note:QA')
rend = lambda n: [{"q": c.render_output(reload=True).question_text, "a": c.render_output(reload=True).answer_text} for c in n.cards()]
out, changed = {}, []
for nid in nids:
    n = col.get_note(nid)
    ref = n["Source"].split(" / ")[0]
    if ref not in V:
        continue
    back, src = V[ref]
    if n["Back"] == back and n["Source"] == src:
        continue
    before = rend(n)
    n["Back"], n["Source"] = back, src
    changed.append(n)
    out[str(nid)] = {"ref": ref, "before": before}
col.update_notes(changed)
for n in changed:
    out[str(n.id)]["after"] = rend(col.get_note(n.id))
json.dump(out, open(params["render_out"], "w"), ensure_ascii=False, indent=1)
result = {"notes": len(nids), "changed": len(changed)}
