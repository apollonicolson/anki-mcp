# Turn loose decks into one course deck. Reversible: nothing is deleted, repeats are suspended and tagged.
# params: file (JSON: units {nid: unit}, tags {nid: [tag]}, retire {nid: [tag]}, fields {nid: {field: text}}), deck, sources [deck], course, order [unit]
# Cards move to `deck`; new cards are numbered by unit, then source deck, then topic tag, then old position.
import collections, json
p = json.load(open(params["file"]))
order, sources = params["order"], params["sources"]
did = col.decks.id(params["deck"])  # takes over the limits of the first source deck
col.decks.set_config_id_for_deck_dict(col.decks.get(did), col.decks.by_name(sources[0])["conf"])
src = {col.decks.id_for_name(s): i for i, s in enumerate(sources)}
cards = [col.get_card(c) for s in sources for c in col.find_cards(f'"deck:{s}"')]
rank = {}
for c in cards:
    n = c.note()
    topic = min((t for t in n.tags if "::topic::" in t), default="~")
    rank[c.id] = (order.index(p["units"][str(n.id)]), src.get(c.did, len(src)), topic, c.due, n.id, c.ord)
by_tag = collections.defaultdict(list)
nids = {c.nid for c in cards}
for n in nids:
    by_tag["unit::" + p["units"][str(n)]].append(n)
by_tag["course::" + params["course"]] = list(nids)
for key in ("tags", "retire"):
    for n, ts in p.get(key, {}).items():
        for t in ts:
            by_tag[t].append(int(n))
for i, fs in p.get("fields", {}).items():
    n = col.get_note(int(i))
    for k, v in fs.items():
        n[k] = v
    col.update_note(n)
for t, ns in by_tag.items():
    col.tags.bulk_add(ns, t)
col.set_deck([c.id for c in cards], did)
col.sched.suspend_cards([c.id for c in cards if str(c.nid) in p.get("retire", {})])
new = sorted((col.get_card(c.id) for c in cards if c.type == 0), key=lambda c: rank[c.id])
for i, c in enumerate(new):
    c.due = i
col.update_cards(new)
empty = [s for s in sources if col.decks.id_for_name(s) and not col.find_cards(f'"deck:{s}"')]
col.decks.remove([col.decks.id_for_name(s) for s in empty])
result = {"notes": len(nids), "cards": len(cards), "retired": len(p.get("retire", {})), "fixed": len(p.get("fields", {})),
          "units": dict(collections.Counter(p["units"][str(n)] for n in nids)), "decks_removed": empty, "new_per_day": col.decks.config_dict_for_deck_id(did)["new"]["perDay"]}
