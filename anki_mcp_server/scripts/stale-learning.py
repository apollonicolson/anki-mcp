# Cards left half-learned long ago ignore the daily limits. Put them back under the limits; history stays.
# params: days (int): only cards last seen more than this many days ago
# Learning cards become new again; relearning cards become reviews due today.
import time
cut = int((time.time() - 86400 * params["days"]) * 1000)
rows = col.db.all("select id, type from cards where queue in (1, 3) and "
                  "coalesce((select max(id) from revlog where cid = cards.id), 0) < ?", cut)
fresh = [i for i, t in rows if t == 1]
lapsed = [col.get_card(i) for i, t in rows if t == 3]
col.sched.schedule_cards_as_new(fresh, restore_position=True, reset_counts=False)
for c in lapsed:
    c.type = c.queue = 2
    c.due, c.left = col.sched.today, 0
col.update_cards(lapsed)


def walk(n, out):
    for k in n.children:
        out[k.name] = [k.new_count, k.learn_count, k.review_count]
    return out


result = {"to_new": len(fresh), "to_review": len(lapsed), "due_by_group": walk(col.sched.deck_due_tree(), {})}
