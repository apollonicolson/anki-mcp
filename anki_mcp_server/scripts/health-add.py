# Add Health QA cards and re-sort the deck's new queue by unit: course units first, then everything else.
import json
D=json.load(open(params['cards']))
ORDER=['H0','H1','H2','H3','H4','H5','H6','H7','H7b','H8','H9','H10']
m=col.models.by_name('QA'); deck='4 Sciences::Health'; did=col.decks.id_for_name(deck)
have={col.get_note(n)['Front'] for n in col.find_notes('note:QA')}
added=[];skipped=[]
for d in D:
    if d['front'] in have: skipped.append(d['front']); continue
    n=col.new_note(m); n['Front']=d['front']; n['Back']=d['back']; n['Source']=d['source']
    n.tags=['course::health','unit::'+d['unit']]+d.get('tags',[])
    col.add_note(n,did); added.append(n.id)
new=sorted((col.get_card(i) for i in col.find_cards(f'"deck:{deck}" is:new')),key=lambda c:c.due)
def key(c):
    u=next((t[6:] for t in c.note().tags if t.startswith('unit::')),None)
    return ORDER.index(u) if u in ORDER else len(ORDER)
new.sort(key=key)  # stable: keeps prior order within a unit; new notes come last in their unit
for i,c in enumerate(new): c.due=i
col.update_cards(new)
import collections
first={}
for c in new:
    first.setdefault(next((t[6:] for t in c.note().tags if t.startswith('unit::')),'other'),c.due)
result={'added':len(added),'skipped':skipped,'unit_start':first}
