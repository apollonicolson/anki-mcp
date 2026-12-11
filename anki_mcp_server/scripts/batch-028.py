import json
D=json.load(open(params['cards'])); deck=params['deck']
m=col.models.by_name('QA'); did=col.decks.id_for_name(deck)
have={col.get_note(n)['Front'] for n in col.find_notes(f'"deck:{deck}"')}
old=sorted((col.get_card(i) for i in col.find_cards(f'"deck:{deck}" is:new')),key=lambda c:c.due)
added=[];skipped=[]
for d in D:
    if d['front'] in have: skipped.append(d['front']); continue
    n=col.new_note(m); n['Front']=d['front']; n['Back']=d['back']; n['Source']=d['source']
    n.tags=['course::greek','unit::'+d['unit'],'lang::grc','greek::grammar']
    col.add_note(n,did); added.append(n.id)
# interleave: one grammar card, then two existing cards, until grammar runs out
seq=[];oi=0
for nid in added:
    seq.append(('n',nid)); seq+= [('c',c) for c in old[oi:oi+2]]; oi+=2
seq+=[('c',c) for c in old[oi:]]
cs=[]
for i,(k,x) in enumerate(seq):
    for c in (col.get_note(x).cards() if k=='n' else [x]): c.due=i; cs.append(c)
col.update_cards(cs)
head=[(c.due,c.note().fields[0][:30]) for c in sorted(cs,key=lambda c:c.due)[:6]]
result={'added':len(added),'skipped':skipped,'old':len(old),'head':head}
