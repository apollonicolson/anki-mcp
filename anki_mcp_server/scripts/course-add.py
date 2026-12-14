# Add QA cards to a course deck and re-sort the deck's new queue by unit.
# params: cards (JSON path: unit, front, back, why, source, tags), deck, order (unit codes), course (tag, optional)
# Subdecks are left alone. Units not in order go last; order within a unit is kept.
import collections, json
cards = json.load(open(params["cards"]))
order, deck = params["order"], params["deck"]
qa = col.models.by_name("QA")
did = col.decks.id_for_name(deck)
have = {col.get_note(n)["Front"] for n in col.find_notes("note:QA")}
added, skipped = [], []
for d in cards:
    if d["front"] in have:
        skipped.append(d["front"])
        continue
    have.add(d["front"])
    n = col.new_note(qa)
    n["Front"], n["Back"], n["Why"], n["Source"] = d["front"], d["back"], d.get("why", ""), d.get("source", "")
    n.tags = ([f"course::{params['course']}"] if params.get("course") else []) + ["unit::" + d["unit"]] + d.get("tags", [])
    col.add_note(n, did)
    added.append(n.id)
new = [col.get_card(i) for i in col.find_cards(f'"deck:{deck}" -"deck:{deck}::*" is:new')]
new.sort(key=lambda c: c.due)


def unit(c):
    return next((t[6:] for t in c.note().tags if t.startswith("unit::")), None)


units = {c.id: unit(c) for c in new}
new.sort(key=lambda c: order.index(units[c.id]) if units[c.id] in order else len(order))
for i, c in enumerate(new):
    c.due = i
col.update_cards(new)
first = {}
for c in new:
    first.setdefault(units[c.id], c.due)
result = {"added": len(added), "skipped": skipped, "unit_start": first, "unit_counts": dict(collections.Counter(map(str, units.values())))}
