# S2H deck fixes from the 12 Dec audits: field edits, new notes placed after a given note, retired notes suspended and tagged.
import json
F=json.load(open(params['fixes']))
deck='1 Devotion::Straight 2 the Heart'; did=col.decks.id_for_name(deck)
ed=[]
for e in F['edits']:
    n=col.get_note(e['nid'])
    for k,v in e['fields'].items(): n[k]=v
    ed.append(n)
col.update_notes(ed)
ret=[r['nid'] for r in F['retire']]
rn=[]
for nid in ret:
    n=col.get_note(nid); n.tags=sorted(set(n.tags)|{'s2h::retired'}); rn.append(n)
col.update_notes(rn)
col.sched.suspend_cards([c.id for nid in ret for c in col.get_note(nid).cards()])
added={}  # after_nid -> [nids]
for a in F['adds']:
    n=col.new_note(col.models.by_name(a['type']))
    for k,v in a['fields'].items(): n[k]=v
    n.tags=a['tags']; col.add_note(n,did)
    added.setdefault(a['after_nid'],[]).append(n.id)
newids={x for v in added.values() for x in v}
old=[c for c in sorted((col.get_card(i) for i in col.find_cards(f'"deck:{deck}" is:new')),key=lambda c:(c.due,c.ord)) if c.nid not in newids]
seq=[];placed=set()
for i,c in enumerate(old):
    seq.append(c)
    last_of_note = i+1==len(old) or old[i+1].nid!=c.nid
    if last_of_note and c.nid in added and c.nid not in placed:
        placed.add(c.nid)
        for nid in added[c.nid]: seq+=sorted(col.get_note(nid).cards(),key=lambda x:x.ord)
missing=[k for k in added if k not in placed]
for k in missing:
    for nid in added[k]: seq+=col.get_note(nid).cards()
for i,c in enumerate(seq): c.due=i
col.update_cards(seq)
result={'edited':len(ed),'retired':len(ret),'added':len(newids),'unplaced_after':missing,'new_cards':len(seq),'active_notes':len(col.find_notes(f'"deck:{deck}" -tag:s2h::retired'))}
