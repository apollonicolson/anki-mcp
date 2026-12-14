# Set fields on notes. params: file (JSON {note_id: {field: text}})
import json
notes = []
for nid, fields in json.load(open(params["file"])).items():
    n = col.get_note(int(nid))
    if any(n[k] != v for k, v in fields.items()):
        for k, v in fields.items():
            n[k] = v
        notes.append(n)
col.update_notes(notes)
result = {"changed": len(notes)}
