import json
D=json.load(open(params['cards']))
m=col.models.by_name('QA'); did=col.decks.id_for_name(params['deck'])
have={col.get_note(n)['Front'] for n in col.find_notes(f'"deck:{params["deck"]}"')}
old=[col.get_card(i) for i in col.find_cards(f'"deck:{params["deck"]}" is:new')]
added=[];skipped=[]
for d in D:
    if d['front'] in have: skipped.append(d['front']); continue
    n=col.new_note(m); n['Front']=d['front']; n['Back']=d['back']; n['Why']=d['why']; n['Source']=d['source']
    n.tags=['course::greek','unit::'+d['unit'],'src::MorphGNT','lang::grc']
    col.add_note(n,did); added.append(n.id)
# order: GV1-GV2 vocab, then McIver aorists, then GV3-GV6, then other old new cards
K=len(added); cs=[]
units=[col.get_note(n).tags for n in added]
early=[n for n,t in zip(added,units) if 'unit::GV1' in t or 'unit::GV2' in t]
late=[n for n in added if n not in set(early)]
aor=[c for c in old if 'unit::McIver16' in c.note().tags]
rest=[c for c in old if c not in aor]
seq=[('n',n) for n in early]+[('c',c) for c in sorted(aor,key=lambda c:c.due)]+[('n',n) for n in late]+[('c',c) for c in sorted(rest,key=lambda c:c.due)]
for i,(k,x) in enumerate(seq):
    for c in (col.get_note(x).cards() if k=='n' else [x]): c.due=i; cs.append(c)
col.update_cards(cs)
r=col.get_note(added[1]).cards()[0].render_output(reload=True)
result={'added':K,'skipped':skipped,'old_new_shifted':len(old),'sample':r.answer_text[-300:]}
