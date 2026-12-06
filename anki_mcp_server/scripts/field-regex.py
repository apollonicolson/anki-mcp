# Regex-replace inside fields of the notes a search finds.
# params: {"query": "<Anki search>", "fields": ["Line", ...], "subs": [[regex, replacement], ...]}
import re

subs = [(re.compile(rx), rep) for rx, rep in params["subs"]]
notes = []
for nid in col.find_notes(params["query"]):
    n = col.get_note(nid)
    changed = False
    for f in params["fields"]:
        if f in n:
            v = n[f]
            for rx, rep in subs:
                v = rx.sub(rep, v)
            if v != n[f]:
                n[f] = v
                changed = True
    if changed:
        notes.append(n)
col.update_notes(notes)
result = {"notes_changed": len(notes)}
