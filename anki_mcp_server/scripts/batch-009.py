# Batch 009: Hebrew vocabulary types -> Hebrew Word (per-source field maps with folds),
# then optional dedupe of cross-source duplicates (same consonants + Strong's).
# params: {"path": 009.params.json, "strongs_csv": path, "dupes_csv": path, "dedupe": bool}
import csv, json, re
from collections import defaultdict

P = json.load(open(params["path"]))
mm = col.models
out = {}

# 1. Target type.
t = P["target"]
dst = mm.by_name(t["name"])
if dst is None:
    dst = mm.new(t["name"])
    for f in t["fields"]:
        mm.add_field(dst, mm.new_field(f))
    for tm in t["templates"]:
        x = mm.new_template(tm["name"])
        x["qfmt"], x["afmt"] = tm["qfmt"], tm["afmt"]
        mm.add_template(dst, x)
    dst["css"] = t["css"]
    mm.add(dst)
    dst = mm.by_name(t["name"])
tord = {f["name"]: f["ord"] for f in dst["flds"]}

def fold(n, field, tmpl):
    # "{A}" -> value of A; "{?A: text}" -> text if A non-empty; trailing "  (comment)" ignored
    tmpl = re.split(r"\s{3,}\(", tmpl)[0]
    def opt(m):
        return m.group(2) if n[m.group(1)].strip() else ""
    s = re.sub(r"\{\?([^:}]+): (.*?)\}(?=\{|$)", opt, tmpl)
    s = re.sub(r"\{([^{}?]+)\}", lambda m: n[m.group(1)], s)
    return s

# 2. Delete the WHV deck-information note (approved; text saved in opendata/work), then
#    fold, then change each source onto the target.
info = [nid for nid in params.get("delete_notes", []) if nid in set(col.find_notes(""))]
col.remove_notes(info)
out["info_notes_deleted"] = len(info)
src_of = {}
for name in P["sources"]:
    src = mm.by_name(name)
    if src is None:
        continue
    nids = list(mm.nids(src["id"]))
    folds = P["fold_before_merge"].get(name, {})
    if folds:
        notes = []
        for nid in nids:
            n = col.get_note(nid)
            new = {f: fold(n, f, tm) for f, tm in folds.items()}
            if name == "Ling. heb - (WHV)" and not n["Occurrences"].strip():
                new["Frequency Sequence"] = n["Frequency Sequence"] and "#" + n["Frequency Sequence"]
            if name == "Ling. heb - (WHV)":
                new["Deck Information"] = n["Deck Information"] if not n["Hebrew Text"].strip() or n["Hebrew Text"] == "x" else \
                    "Schwartz-Groves WHV"
            for f, v in new.items():
                n[f] = v
            notes.append(n)
        col.update_notes(notes)
    fmap_names = P["fields"][name]
    fmap = {f["ord"]: (tord[fmap_names[f["name"]]] if fmap_names.get(f["name"]) else None) for f in src["flds"]}
    cmap = {int(k): v for k, v in P["templates"][name].items()}
    for nid in nids:
        src_of[nid] = name
    if nids:
        mm.change(src, nids, dst, fmap, cmap)
    out[name] = len(nids)

# 3. After-merge steps.
strongs = {}
ok = ("exact", "consonants", "defective", "prefix", "given")
for r in csv.DictReader(open(params["strongs_csv"])):
    if r["strongs"] and r["confidence"].startswith(ok) and "conflict" not in r["confidence"]:
        strongs[int(r["nid"])] = r["strongs"]
notes = []
for nid, name in src_of.items():
    n = col.get_note(nid)
    if name == "Ling. Hebrew, Ross":
        snd = re.findall(r"\[sound:[^\]]+\]", n["Hebrew"])
        if snd:
            n["Audio (modern)"] = " ".join(snd)
            n["Hebrew"] = re.sub(r"\s*<br\s*/?>\s*", " ", re.sub(r"\[sound:[^\]]+\]", "", n["Hebrew"])).strip()
        n["Source"] = "Ross, Introducing Biblical Hebrew"
        pos = [t.split("::", 2)[2].replace("_", " ") for t in n.tags if t.startswith("heb::pos::")]
        if pos and not n["Part of speech"]:
            n["Part of speech"] = ", ".join(pos)
    elif name == "Ling. Hebrew, Tasker":
        n["Source"] = "Tasker"
        n["Strong's"] = n["Strong's"].replace("&nbsp;", " ").strip()
    if not n["Strong's"] and nid in strongs:
        n["Strong's"] = strongs[nid]
    n["Reverse"] = "y"
    notes.append(n)
col.update_notes(notes)
out["after_merge"] = len(notes)

# 4. Dedupe: one note per (consonants, Strong's) group across sources.
if params.get("dedupe"):
    groups = defaultdict(list)
    for r in csv.DictReader(open(params["dupes_csv"])):
        if r["strongs"] and int(r["nid"]) in strongs:  # confident matches only
            groups[(r["consonants"], r["strongs"])].append(int(r["nid"]))
    rank = {"Ling. Hebrew, Tasker": 0, "Ling. Hebrew, Ross": 1, "Ling. heb - (WHV)": 2}
    existing = set(col.find_notes(f"mid:{dst['id']}"))
    delete, merged, skipped = [], 0, []
    plain = lambda s: re.sub(r"<[^>]+>|&nbsp;", " ", s).strip().lower()
    for key, nids in groups.items():
        nids = [x for x in nids if x in existing]
        if len({src_of.get(x) for x in nids}) < 2:
            continue
        revs = {x: col.db.scalar("select count() from revlog where cid in (select id from cards where nid=?)", x) for x in nids}
        if sum(1 for x in nids if revs[x]) > 1:
            skipped.append(list(key))
            continue
        keep = sorted(nids, key=lambda x: (-revs[x], rank.get(src_of.get(x), 3)))[0]
        k = col.get_note(keep)
        order = ["Ling. heb - (WHV)", "Ling. Hebrew, Ross", "Ling. Hebrew, Tasker"]
        members = sorted(nids, key=lambda x: order.index(src_of.get(x)) if src_of.get(x) in order else 3)
        for x in nids:
            if x == keep:
                continue
            o = col.get_note(x)
            for part in re.split(r"<div class=more>|</div>", o["Gloss"]):
                if plain(part) and plain(part) not in plain(k["Gloss"]):
                    k["Gloss"] += f"<div class=more>{part.strip()}</div>"
            for f in ["Example", "Notes", "Frequency", "Part of speech", "Strong's"]:
                if o[f].strip() and o[f] not in k[f]:
                    k[f] = o[f] if not k[f].strip() else k[f] + " · " + o[f]
            if o["Source"].strip() and o["Source"] not in k["Source"]:
                k["Source"] = (k["Source"] + "; " if k["Source"] else "") + o["Source"]
            k.tags = sorted(set(k.tags) | set(o.tags))
            delete.append(x)
        # one audio clip and one picture: first non-empty in WHV, Ross, Tasker order;
        # a WHV picture is only the word written out, so a real picture wins over it
        k["Audio (modern)"] = next((col.get_note(x)["Audio (modern)"] for x in members if col.get_note(x)["Audio (modern)"].strip()), "")
        pics = [(src_of.get(x), col.get_note(x)["Picture"]) for x in members if col.get_note(x)["Picture"].strip()]
        real = [p for s_, p in pics if s_ != "Ling. heb - (WHV)"]
        k["Picture"] = (real or [p for _, p in pics] or [""])[0]
        col.update_note(k)
        merged += 1
    col.remove_notes(delete)
    out.update({"groups_merged": merged, "notes_deleted": len(delete), "groups_skipped_both_reviewed": skipped})

result = out
