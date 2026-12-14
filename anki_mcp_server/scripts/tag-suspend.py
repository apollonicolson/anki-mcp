# params: ids [note ids], tag: tag the notes and suspend their cards (reversible retire)
col.tags.bulk_add(params["ids"], params["tag"])
cids = [c for n in params["ids"] for c in col.card_ids_of_note(n)]
col.sched.suspend_cards(cids)
result = {"notes": len(params["ids"]), "cards": len(cids)}
