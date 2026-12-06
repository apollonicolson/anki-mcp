# params: target {name, fields, templates [{name, qfmt, afmt}], css, cloze?},
#         sources [names], fields {source_field: target_field} (default: same name)
# Creates the target if missing, then moves every source's notes onto it.
# Schema change: forces a full AnkiWeb upload, so it belongs in a review batch.
t = params["target"]
dst = col.models.by_name(t["name"])
if dst is None:
    mm = col.models
    dst = mm.new(t["name"])
    if t.get("cloze"):
        dst["type"] = 1
    for f in t["fields"]:
        mm.add_field(dst, mm.new_field(f))
    for tm in t["templates"]:
        tmpl = mm.new_template(tm["name"])
        tmpl["qfmt"], tmpl["afmt"] = tm["qfmt"], tm["afmt"]
        mm.add_template(dst, tmpl)
    dst["css"] = t.get("css", dst["css"])
    mm.add(dst)
    dst = mm.by_name(t["name"])
rename = params.get("fields") or {}
by_name = {f["name"]: f["ord"] for f in dst["flds"]}
moved, report = 0, []
for name in params["sources"]:
    src = col.models.by_name(name)
    if src is None or src["id"] == dst["id"]:
        continue
    nids = col.models.nids(src["id"])
    fmap = {f["ord"]: by_name.get(rename.get(f["name"], f["name"])) for f in src["flds"]}
    lost = [f["name"] for f in src["flds"] if fmap[f["ord"]] is None]
    if lost:
        report.append({"source": name, "skipped": "fields with no target: %s" % lost})
        continue
    cmap = {tm["ord"]: (tm["ord"] if tm["ord"] < len(dst["tmpls"]) else None) for tm in src["tmpls"]}
    if nids:
        col.models.change(src, nids, dst, fmap, cmap)
    moved += len(nids)
    report.append({"source": name, "notes": len(nids)})
result = {"target": t["name"], "notes_moved": moved, "sources": report}
