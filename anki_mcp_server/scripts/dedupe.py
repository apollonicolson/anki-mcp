# Delete judged duplicate notes and clear the duplicate tags of the groups judged.
# params: {"path": json} with {"delete_notes": [nid], "clear_tags": [tag]}
import json

p = json.load(open(params["path"]))
existing = set(col.find_notes(""))
for tag in p.get("clear_tags", []):
    nids = col.find_notes(f'"tag:{tag}"')
    if nids:
        col.tags.bulk_remove(nids, tag)
dups = [n for n in p["delete_notes"] if n in existing]
col.remove_notes(dups)
result = {"deleted": len(dups), "missing": len(p["delete_notes"]) - len(dups),
          "tags_cleared": len(p.get("clear_tags", []))}
