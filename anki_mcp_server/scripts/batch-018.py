# Batch 018: merge held duplicates. Edit the kept note, union tags, delete the others.
# Renders every card of every touched note before and after, written to params["render_out"].
# params: {"path": json} with {"edits": [{keep, delete: [nid], fields: {name: value}}],
#          "hebrew": [{keep, members: [WHV, Ross, Tasker nids]}], "render_out": path}
import json, re

P = json.load(open(params["path"]))
existing = set(col.find_notes(""))


def render(nid):
    if nid not in existing:
        return None
    n = col.get_note(nid)
    out = {"type": n.note_type()["name"], "fields": dict(n.items()), "tags": sorted(n.tags), "cards": []}
    for c in n.cards():
        r = c.render_output(reload=True)
        out["cards"].append({"ord": c.ord, "deck": col.decks.name(c.did), "reps": c.reps,
                             "q": r.question_text, "a": r.answer_text})
    return out


touched = [e["keep"] for e in P["edits"]] + [x for e in P["edits"] for x in e["delete"]] + \
          [x for h in P["hebrew"] for x in h["members"]]
before = {str(n): render(n) for n in touched}

delete = []
for e in P["edits"]:
    k = col.get_note(e["keep"])
    for f, v in e["fields"].items():
        k[f] = v
    for x in e["delete"]:
        k.tags = sorted(set(k.tags) | set(col.get_note(x).tags))
        delete.append(x)
    col.update_note(k)

plain = lambda s: re.sub(r"<[^>]+>|&nbsp;", " ", s).strip().lower()
for h in P["hebrew"]:
    k = col.get_note(h["keep"])
    others = [x for x in h["members"] if x != h["keep"] and x in existing]
    for x in others:
        o = col.get_note(x)
        have = {plain(i) for i in re.split(r"[,;]|<div class=more>|</div>", k["Gloss"]) if plain(i)}
        for part in re.split(r"<div class=more>|</div>", o["Gloss"]):
            items = [i.strip() for i in re.split(r"[,;]", re.sub(r"<[^>]+>", "", part)) if plain(i) and plain(i) not in have]
            if items:
                k["Gloss"] += "<div class=more>" + ", ".join(items) + "</div>"
                have |= {plain(i) for i in items}
        for f in ["Example", "Notes", "Frequency", "Part of speech", "Strong's", "Tiberian"]:
            if o[f].strip() and o[f] not in k[f]:
                k[f] = o[f] if not k[f].strip() else (k[f] if f in ("Tiberian", "Strong's") else k[f] + " · " + o[f])
        if o["Source"].strip() and o["Source"] not in k["Source"]:
            k["Source"] = (k["Source"] + "; " if k["Source"] else "") + o["Source"]
        k.tags = sorted(set(k.tags) | set(o.tags))
        delete.append(x)
    # audio: keep every distinct clip, the kept note's first
    clips = re.findall(r"\[sound:[^\]]+\]", k["Audio (modern)"])
    for x in h["members"]:
        if x in existing:
            clips += [s for s in re.findall(r"\[sound:[^\]]+\]", col.get_note(x)["Audio (modern)"]) if s not in clips]
    k["Audio (modern)"] = "".join(clips)
    # picture: the kept note's own, else a real picture (Ross/Tasker), else the WHV word image
    if not k["Picture"].strip():
        whv = h["members"][0]
        order = [x for x in h["members"] if x != whv] + [whv]
        k["Picture"] = next((col.get_note(x)["Picture"] for x in order
                             if x in existing and col.get_note(x)["Picture"].strip()), "")
    for f, v in h.get("fields", {}).items():
        k[f] = v
    col.update_note(k)

col.remove_notes(delete)
existing = set(col.find_notes(""))
after = {str(n): render(n) for n in touched}
json.dump({"before": before, "after": after}, open(P["render_out"], "w"), ensure_ascii=False, indent=1)
result = {"kept_edited": len(P["edits"]) + len(P["hebrew"]), "deleted": len(delete)}
