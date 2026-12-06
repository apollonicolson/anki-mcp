# Batch 007: two-way note types -> Term (reverse card gated on the Reverse field),
# then delete note types that hold no notes (Anki's stock types are kept).
# params: {"sources": {name: {"fields": {src: dst}, "always_reverse": bool}}, "css": str, "keep_empty": [names]}
import json

if "path" in params:
    params = json.load(open(params["path"]))
mm = col.models
dst = mm.by_name("Term")
if dst is None:
    dst = mm.new("Term")
    for f in ["Term", "Definition", "Notes", "Image", "Source", "Reverse"]:
        mm.add_field(dst, mm.new_field(f))
    for name, q, a in [
        ("Forward", "{{Term}}",
         "{{FrontSide}}<hr id=answer><div class=answer>{{Definition}}</div>"
         "{{#Image}}<div class=image>{{Image}}</div>{{/Image}}{{#Notes}}<div class=why>{{Notes}}</div>{{/Notes}}"
         "{{#Source}}<div class=source>{{Source}}</div>{{/Source}}"),
        ("Reverse", "{{#Reverse}}{{Definition}}{{#Image}}<div class=image>{{Image}}</div>{{/Image}}{{/Reverse}}",
         "{{FrontSide}}<hr id=answer><div class=answer>{{Term}}</div>{{#Notes}}<div class=why>{{Notes}}</div>{{/Notes}}"
         "{{#Source}}<div class=source>{{Source}}</div>{{/Source}}"),
    ]:
        t = mm.new_template(name)
        t["qfmt"], t["afmt"] = q, a
        mm.add_template(dst, t)
    dst["css"] = params["css"]
    mm.add(dst)
    dst = mm.by_name("Term")
by_name = {f["name"]: f["ord"] for f in dst["flds"]}
report = []
for name, spec in params["sources"].items():
    src = mm.by_name(name)
    if src is None:
        continue
    nids = list(mm.nids(src["id"]))
    fmap = {f["ord"]: by_name.get(spec["fields"].get(f["name"], f["name"])) for f in src["flds"]}
    lost = [f["name"] for f in src["flds"] if fmap[f["ord"]] is None]
    if lost:
        report.append({"source": name, "skipped": lost})
        continue
    cmap = {t["ord"]: (t["ord"] if t["ord"] < 2 else None) for t in src["tmpls"]}
    if nids:
        mm.change(src, nids, dst, fmap, cmap)
        if spec.get("always_reverse"):
            notes = []
            for nid in nids:
                n = col.get_note(nid)
                n["Reverse"] = "y"
                notes.append(n)
            col.update_notes(notes)
    report.append({"source": name, "notes": len(nids)})

keep = set(params.get("keep_empty", []))
deleted = []
for m in mm.all_names_and_ids():
    if m.name not in keep and m.name != "Term" and not mm.nids(m.id):
        mm.remove(m.id)
        deleted.append(m.name)
result = {"merged": report, "notetypes_deleted": len(deleted), "deleted": deleted}
