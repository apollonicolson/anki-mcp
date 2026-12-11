import json
D=json.load(open(params['cards']))
m=col.models.by_name('QA'); did=col.decks.id_for_name('4 Sciences::Health')
existing={col.get_note(n)['Front'] for n in col.find_notes('note:QA')}
start=params['start']
later=[col.get_card(i) for i in col.find_cards('deck:"4 Sciences::Health" is:new')]
later=[c for c in later if c.due>=start]
added=[];skipped=[]
for d in D:
    if d['front'] in existing: skipped.append(d['front']); continue
    n=col.new_note(m); n['Front']=d['front']; n['Back']=d['back']; n['Source']=d['source']
    n.tags=['course::health','unit::'+d['unit'],'src::EGW::MH']
    col.add_note(n,did); added.append((d['unit'],n.id))
K=len(added)
for c in later: c.due+=K
cs=list(later)
for i,(u,nid) in enumerate(sorted(added,key=lambda x:x[0])):
    for c in col.get_note(nid).cards(): c.due=start+i; cs.append(c)
col.update_cards(cs)
q=sorted((col.get_card(i).due,col.get_card(i).note().fields[0][:40]) for i in col.find_cards('deck:"4 Sciences::Health" is:new'))
result={'added':K,'skipped':skipped,'shifted':len(later),'around_start':q[start-1:start+1],'around_end':q[start+K-1:start+K+1]}
