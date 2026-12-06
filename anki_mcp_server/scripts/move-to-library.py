# params: notetypes [names], prefix (default "Library")
# Moves every card of those note types to <prefix>::<its current deck path>.
prefix = params.get("prefix", "Library")
moved, decks_made = 0, set()
for name in params["notetypes"]:
    m = col.models.by_name(name)
    if m is None:
        raise ValueError("unknown notetype: %r" % name)
    by_deck = {}
    for cid, did in col.db.all(
            "select c.id, c.did from cards c join notes n on n.id = c.nid where n.mid = ?", m["id"]):
        by_deck.setdefault(did, []).append(cid)
    for did, cids in by_deck.items():
        old = col.decks.name(did)
        if old.split("::")[0] == prefix:
            continue
        target = col.decks.id(prefix + "::" + old)
        decks_made.add(target)
        col.set_deck(cids, target)
        moved += len(cids)
result = {"cards_moved": moved, "target_decks": len(decks_made)}
