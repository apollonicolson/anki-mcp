# Move cards into one-level course decks; tag each note with its old deck path.
# params: {"map": [[old_prefix, course_deck, extra_tag_or_empty], ...]}  first match wins,
#          "skip_prefixes": [..]}  (e.g. Library::, already-flat course decks)
# The old path becomes src::<path> (spaces -> _). Empty old decks are left for a batch.
import re

rules = params["map"]
skip = tuple(params.get("skip_prefixes", []))
moved = {}
unmatched = {}
by_target = {}
for did_name in col.decks.all_names_and_ids():
    name = did_name.name
    if name.startswith(skip):
        continue
    target = extra = None
    for prefix, course, tag in rules:
        if name == prefix or name.startswith(prefix + "::"):
            target, extra = course, tag
            break
    cids = col.decks.cids(did_name.id, children=False)
    if not cids:
        continue
    if target is None:
        unmatched[name] = len(cids)
        continue
    if name == target:
        continue
    by_target.setdefault((target, extra), []).append((name, cids))

for (target, extra), entries in by_target.items():
    tid = col.decks.id(target)
    for name, cids in entries:
        src = "src::" + re.sub(r"\s+", "_", name)
        nids = list({col.get_card(c).nid for c in cids})
        col.tags.bulk_add(nids, src + (" " + extra if extra else ""))
        col.set_deck(cids, tid)
        moved[target] = moved.get(target, 0) + len(cids)

result = {"moved": moved, "total": sum(moved.values()), "unmatched": unmatched}
