# Give a subdeck its own place and daily limit, hold its old new cards, and put named notes first.
# params: deck, to (new full name), preset (name), new_per_day, hold (search for new cards to suspend), hold_tag, first (id prefix of guids, in file order)
d = col.decks.by_name(params["deck"])
if d:
    col.decks.rename(d, params["to"])
d = col.decks.by_name(params["to"])
d["conf"] = next(c["id"] for c in col.decks.all_config() if c["name"] == params["preset"])
d["newLimit"] = params["new_per_day"]
col.decks.save(d)
held = list(col.find_cards(params["hold"]))
nids = list({col.get_card(c).nid for c in held})
col.tags.bulk_add(nids, params["hold_tag"])
col.sched.suspend_cards(held)
cards = [col.get_card(c) for c in col.db.list(
    "select c.id from cards c join notes n on n.id = c.nid where n.guid like ? and c.queue = 0 order by n.id", params["first"] + "%")]
for i, c in enumerate(cards):
    c.due = i
col.update_cards(cards)


def find(n, name):
    if n.name == name:
        return n
    for k in n.children:
        r = find(k, name)
        if r:
            return r


g = find(col.sched.deck_due_tree(), params["to"].split("::")[0])
result = {"held": len(held), "first": len(cards), "group": [g.new_count, g.learn_count, g.review_count],
          "decks": {k.name: [k.new_count, k.review_count] for k in g.children if k.new_count or k.review_count}}
