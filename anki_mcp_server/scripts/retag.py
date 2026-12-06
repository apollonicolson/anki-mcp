# params: query (Anki search), add [tags], remove [tags], rename {old: new}
nids = col.find_notes(params.get("query", "")) if params.get("query") is not None else []
if params.get("add"):
    col.tags.bulk_add(nids, " ".join(params["add"]))
if params.get("remove"):
    col.tags.bulk_remove(nids, " ".join(params["remove"]))
for old, new in (params.get("rename") or {}).items():
    col.tags.rename(old, new)
result = {"notes": len(nids)}
