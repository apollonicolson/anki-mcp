# Make a deck's notes match a record file, keeping review history. Safe to repeat.
# params: built (JSON list of {id, tags, fields}), deck, notetype, base_tags [tag],
#         state (the built file that was last applied; may not exist yet)
# The entry id is the note's guid. A field that differs from what was last written was edited in
# Anki: it is left alone and listed under "edited". Carry those into the record and build again.
# After apply with nothing under "edited", copy `built` over `state`.
import json, os
built = json.load(open(params["built"]))
last = {e["id"]: e["fields"] for e in json.load(open(params["state"]))} if os.path.exists(params["state"]) else {}
model, did = col.models.by_name(params["notetype"]), col.decks.id(params["deck"])
added, changed, edited = [], [], []
for e in built:
    tags = params.get("base_tags", []) + e["tags"]
    nid = col.db.scalar("select id from notes where guid = ?", e["id"])
    if nid is None:
        n = col.new_note(model)
        n.guid, n.tags = e["id"], tags
        for k, v in e["fields"].items():
            n[k] = v
        col.add_note(n, did)
        added.append(e["id"])
        continue
    n, before, dirty = col.get_note(nid), last.get(e["id"], {}), False
    for k, v in e["fields"].items():
        if k in before and n[k] != before[k] and n[k] != v:
            edited.append({"id": e["id"], "field": k, "anki": n[k], "last_written": before[k], "record": v})
            continue
        if n[k] != v:
            n[k], dirty = v, True
    if dirty:
        col.update_note(n)
        changed.append(e["id"])
ids = {e["id"] for e in built}
gone = [i for i in last if i not in ids]
result = {"added": added, "changed": changed, "edited": edited, "no_longer_in_record": gone}
