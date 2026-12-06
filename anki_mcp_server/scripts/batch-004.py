# Batch 004: duplicate notes judged true copies, the AU Civics deck, empty decks.
# params: {"path": "<004.params.json>"}
import json

p = json.load(open(params["path"]))
existing = set(col.find_notes(""))

# 1. Note where else an Ellen White passage appears, before deleting its copy.
for nid, tag in p["also_tags"]:
    if nid in existing:
        col.tags.bulk_add([nid], tag)

# 2. The judged groups are done: drop their dup::sem tags from the notes that stay.
for g in p["processed_groups"]:
    nids = col.find_notes(f"tag:{g}")
    if nids:
        col.tags.bulk_remove(nids, g)

# 3. Delete true duplicates and the AU Civics notes.
dups = [n for n in p["delete_notes"] if n in existing]
au = list(col.find_notes(f'"tag:{p["au_civics_tag"]}"'))
col.remove_notes(dups + au)

# 4. Delete decks that hold no cards, deepest first. Keep Default and Library roots with cards.
removed = []
names = sorted(col.decks.all_names_and_ids(), key=lambda d: -d.name.count("::"))
for d in names:
    if d.id == 1:
        continue
    if not col.decks.cids(d.id, children=True):
        col.decks.remove([d.id])
        removed.append(d.name)

result = {"dup_notes_deleted": len(dups), "au_civics_deleted": len(au),
          "empty_decks_removed": len(removed), "sample_decks": removed[:8]}
