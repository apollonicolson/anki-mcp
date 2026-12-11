# Hebrew Word notes for OSHB lemmas (10+ occurrences) missing from the deck; appended to the new queue by frequency.
import json
D=sorted(json.load(open(params['cards'])),key=lambda d:-d['count'])
m=col.models.by_name('Hebrew Word'); deck='1 Devotion::Biblical Hebrew'; did=col.decks.id_for_name(deck)
have={col.get_note(n)["Strong's"].strip() for n in col.find_notes('"note:Hebrew Word"')}
nxt=max([c.due for c in (col.get_card(i) for i in col.find_cards(f'"deck:{deck}" is:new'))],default=0)+1
added=[];skipped=[]
for d in D:
    if d['strongs'] in have: skipped.append(d['strongs']); continue
    n=col.new_note(m)
    for k,v in (('Hebrew',d['heb']),('Gloss',d['gloss']),('Part of speech',d['pos']),("Strong's",d['strongs']),('Frequency',d['freq']),('Tiberian',d['tib'] or ''),('Source','OSHB lemma counts; BDB lexical index gloss (Open Scriptures, CC BY 4.0)'),('Reverse','y')):
        n[k]=v
    n.tags=['track::hebrew','src::OSHB','heb::pos::'+d['pos'].replace(' ','-')]
    col.add_note(n,did); added.append(n.id)
cards=[c for nid in added for c in col.get_note(nid).cards()]
for i,c in enumerate(sorted(cards,key=lambda c:(added.index(c.nid),c.ord))): c.due=nxt+i
col.update_cards(cards)
result={'added':len(added),'cards':len(cards),'skipped':skipped,'first_due':nxt}
