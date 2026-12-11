import json
D=json.load(open(params['cards']))
name=params['deck']
did=col.decks.id(name, create=True)
m=col.models.by_name('QA')
have={col.get_note(n)['Front'] for n in col.find_notes(f'"deck:{name}"')}
added=[]
for d in D:
    if d['front'] in have: continue
    n=col.new_note(m)
    n['Front']=d['front']; n['Back']=d['back']; n['Why']=d['why']; n['Source']=d['source']
    n.tags=['course::health','lang::de','track::german','egw::sga','unit::'+d['unit']]
    col.add_note(n,did); added.append(n.id)
cs=[]
for i,nid in enumerate(added):
    for c in col.get_note(nid).cards():
        c.due=i; cs.append(c)
col.update_cards(cs)
samp=[col.get_note(added[k]).cards()[0].render_output(reload=True).answer_text[-400:] for k in (0,len(added)//2,len(added)-1)] if added else []
result={'added':len(added),'deck':name,'samples':samp}
