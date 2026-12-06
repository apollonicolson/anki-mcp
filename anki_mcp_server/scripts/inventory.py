# Read-only. params: out (path for the full JSON). Returns a summary.
import json, re, time

DAY = 86400
cut90 = int((time.time() - 90 * DAY) * 1000)
strip = lambda s: re.sub(r"<[^>]+>|&nbsp;|\s+", " ", s).strip().lower()

decks = {d.id: d.name for d in col.decks.all_names_and_ids()}
rows = col.db.all(
    "select c.did, count(distinct c.nid), count(*), "
    "sum(c.queue = -1), sum(c.type = 0) from cards c group by c.did")
rev = dict((r[0], r[1:]) for r in col.db.all(
    "select c.did, count(*), sum(r.ease = 1 and r.type = 1) from revlog r "
    "join cards c on c.id = r.cid where r.id > ? group by c.did", cut90))
rev_all = dict((r[0], r[1:]) for r in col.db.all(
    "select c.did, count(*), sum(r.type = 1), sum(r.ease = 1 and r.type = 1), max(r.id) "
    "from revlog r join cards c on c.id = r.cid group by c.did"))
deck_rows = []
for did, notes, cards, susp, new in rows:
    n90, lapses90 = rev.get(did, (0, 0))
    n_all, reviews_all, lapses_all, last = rev_all.get(did, (0, 0, 0, None))
    deck_rows.append({"deck": decks.get(did, str(did)), "notes": notes, "cards": cards,
                      "suspended": susp or 0, "new": new or 0, "reviews_90d": n90,
                      "lapses_90d": lapses90 or 0, "revlog_all": n_all,
                      "reviews_all": reviews_all or 0, "lapses_all": lapses_all or 0,
                      "last_review": time.strftime("%Y-%m-%d", time.localtime(last / 1000)) if last else None})
deck_rows.sort(key=lambda d: -d["notes"])

usage = dict(col.db.all("select mid, count(*) from notes group by mid"))
models, families = [], {}
for m in col.models.all():
    sig = ("cloze" if m["type"] == 1 else "std", tuple(f["name"] for f in m["flds"]), len(m["tmpls"]))
    base = re.sub(r"(\++|-[0-9a-f]{5})$", "", m["name"]).strip()
    entry = {"name": m["name"], "id": m["id"], "notes": usage.get(m["id"], 0),
             "fields": list(sig[1]), "templates": sig[2], "kind": sig[0]}
    models.append(entry)
    families.setdefault(json.dumps(sig), {"signature": {"kind": sig[0], "fields": list(sig[1]),
                                                        "templates": sig[2]},
                                          "bases": set(), "members": []})
    families[json.dumps(sig)]["bases"].add(base)
    families[json.dumps(sig)]["members"].append(entry["name"])
fam = sorted(({"signature": f["signature"], "bases": sorted(f["bases"]),
               "members": len(f["members"]),
               "notes": sum(usage.get(col.models.by_name(n)["id"], 0) for n in f["members"]),
               "names": f["members"][:40]} for f in families.values()), key=lambda f: -f["notes"])

seen, dup_groups = {}, 0
for nid, mid, sfld in col.db.all("select id, mid, sfld from notes"):
    k = strip(str(sfld))
    if k:
        seen.setdefault(k, []).append(nid)
dups = {k: v for k, v in seen.items() if len(v) > 1}
dup_notes = sum(len(v) - 1 for v in dups.values())

empty = col.db.scalar("select count(*) from notes where replace(flds, char(31), '') = ''")
leeches = len(col.find_notes("tag:leech"))
no_cards = col.db.scalar("select count(*) from notes where id not in (select nid from cards)")
total_rev90 = col.db.scalar("select count(*) from revlog where id > ?", cut90)

full = {"generated": time.strftime("%Y-%m-%d %H:%M"), "notes": col.note_count(),
        "cards": col.card_count(), "decks": deck_rows, "models": models, "families": fam,
        "duplicates": {"groups": len(dups), "extra_notes": dup_notes,
                       "sample": [{"key": k[:80], "ids": v[:10]} for k, v in
                                  sorted(dups.items(), key=lambda kv: -len(kv[1]))[:200]]},
        "empty_notes": empty, "leeches": leeches, "notes_without_cards": no_cards,
        "reviews_90d": total_rev90,
        "guids": [g for (g,) in col.db.all("select guid from notes")]}
with open(params["out"], "w") as fh:
    json.dump(full, fh)
result = {k: full[k] for k in ("notes", "cards", "empty_notes", "leeches",
                               "notes_without_cards", "reviews_90d")}
result.update(decks=len(deck_rows), models=len(models), families=len(fam),
              duplicate_groups=len(dups), duplicate_extra_notes=dup_notes,
              decks_with_reviews_90d=sum(1 for d in deck_rows if d["reviews_90d"]))
