# params: field, and either values {note_id: text} or query + value (same text for all),
# or file: path to a JSON object holding those params
if params.get("file"):
    import json
    params = {**json.load(open(params["file"])), **params}
field = params["field"]
values = {int(k): v for k, v in (params.get("values") or {}).items()}
if not values and params.get("query"):
    values = {nid: params["value"] for nid in col.find_notes(params["query"])}
changed, skipped = [], []
for nid, text in values.items():
    note = col.get_note(nid)
    if field not in note:
        skipped.append(nid)
        continue
    if note[field] != text:
        note[field] = text
        changed.append(note)
col.update_notes(changed)
result = {"changed": len(changed), "skipped_no_field": skipped[:50]}
