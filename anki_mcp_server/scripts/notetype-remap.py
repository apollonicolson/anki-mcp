# params: from, to, fields {from_field: to_field}, templates {from_name: to_name} (optional)
# Schema change: forces a full AnkiWeb upload, so it belongs in a review batch.
src = col.models.by_name(params["from"])
dst = col.models.by_name(params["to"])
if src is None or dst is None:
    raise ValueError("unknown notetype: %r or %r" % (params["from"], params["to"]))
nids = col.models.nids(src["id"])
by_name = {f["name"]: f["ord"] for f in dst["flds"]}
fields = params.get("fields") or {f["name"]: f["name"] for f in src["flds"] if f["name"] in by_name}
fmap = {f["ord"]: by_name.get(fields.get(f["name"])) for f in src["flds"]}
tnames = {t["name"]: t["ord"] for t in dst["tmpls"]}
templates = params.get("templates") or {}
cmap = {t["ord"]: tnames.get(templates.get(t["name"], t["name"]), t["ord"] if t["ord"] < len(dst["tmpls"]) else None)
        for t in src["tmpls"]}
if nids:
    col.models.change(src, nids, dst, fmap, cmap)
result = {"notes": len(nids), "fmap": fmap, "cmap": cmap}
