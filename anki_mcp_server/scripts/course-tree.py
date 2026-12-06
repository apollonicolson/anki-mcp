# Group course decks under priority parents, split decks by tag, set presets and new-card limits.
# params: {"groups": {"1 Devotion": ["Bible", ...], ...},
#          "splits": [[from_deck, tag_query, to_course], ...],
#          "presets": {name: {"retention": f, "new": n}},            # created or updated
#          "deck_preset": {course: preset_name},                     # unlisted courses -> "default_preset"
#          "default_preset": name, "group_preset": name,
#          "active": {course: new_per_day}}                          # deck-level override; others get preset's new/day
groups = params["groups"]
course_group = {c: g for g, cs in groups.items() for c in cs}
full = lambda c: f"{course_group[c]}::{c}" if c in course_group else c

# 1. Presets.
by_name = {c["name"]: c for c in col.decks.all_config()}
pid = {}
for name, s in params["presets"].items():
    conf = by_name.get(name) or col.decks.get_config(col.decks.add_config_returning_id(name))
    conf["new"]["perDay"] = s["new"]
    conf["rev"]["perDay"] = s.get("rev", 9999)
    conf["desiredRetention"] = s["retention"]
    col.decks.update_config(conf)
    pid[name] = conf["id"]

# 2. Split decks by tag before renaming (paths are still the flat course names).
split_moved = {}
for src, tagq, dest in params["splits"]:
    cids = col.find_cards(f'"deck:{src}" -"deck:{src}::*" {tagq}')
    if cids:
        col.set_deck(cids, col.decks.id(dest))
    split_moved[dest] = len(cids)

# 3. Rename each course under its group (creates the group parents).
renamed = []
for c in course_group:
    did = col.decks.id_for_name(c)
    if did is None:  # already grouped: find it by its leaf name outside Library
        did = next((d.id for d in col.decks.all_names_and_ids()
                    if d.name.split("::")[-1] == c and d.name.count("::") == 1
                    and not d.name.startswith("Library")), None)
    if did is None:
        did = col.decks.id(full(c))  # create, e.g. a course with no cards yet
    else:
        col.decks.rename(did, full(c))
    renamed.append(full(c))

# 4. Presets and limits.
for g in groups:
    d = col.decks.by_name(g)
    col.decks.set_config_id_for_deck_dict(d, pid[params["group_preset"]])
active = params.get("active", {})
for c in course_group:
    d = col.decks.by_name(full(c))
    if c in params.get("keep_preset", []):
        pass
    else:
        col.decks.set_config_id_for_deck_dict(d, pid[params["deck_preset"].get(c, params["default_preset"])])
    d = col.decks.by_name(full(c))
    d["newLimit"] = active.get(c)
    col.decks.save(d)

# 5. Drop group parents left empty by a regroup.
dropped = []
for name in params.get("drop_if_empty", []):
    did = col.decks.id_for_name(name)
    if did and not col.decks.cids(did, children=True):
        col.decks.remove([did])
        dropped.append(name)

result = {"dropped": dropped, "renamed": len(renamed), "split_moved": split_moved, "presets": pid,
          "fsrs_enabled": bool(col.get_config("fsrs", False)),
          "unmatched_top": sorted({n.name.split("::")[0] for n in col.decks.all_names_and_ids()} - set(groups))}
