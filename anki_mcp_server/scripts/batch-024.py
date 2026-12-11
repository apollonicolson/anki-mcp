import collections
SYS=['cardiovascular','respiratory','renal','gastrointestinal','endocrine','reproductive','hematology_oncology','msk_skin','neurology']
def unit(tags):
    D={t.split('::')[2] for t in tags if t.startswith('med::discipline::')}
    S={t for t in tags if t.startswith('med::system::')}
    if D & {'psychiatry','psychology'}: return 'Med6'
    if D & {'microbiology','immunology'}: return 'Med2'
    if D & {'anatomy','embryology','physiology','biochemistry','genetics'} and not D & {'pathology','pharmacology'}: return 'Med0'
    if 'general_principles' in D and not S: return 'Med1'
    if 'pharmacology' in D: return 'Med4'
    if 'pathology' in D: return 'Med3'
    return 'Med0'  # untagged: src Physiol. and Anat.
def sysk(tags):
    S=[t.split('::')[2] for t in tags if t.startswith('med::system::')]
    return min((SYS.index(s) for s in S if s in SYS), default=-1)
nids=col.find_notes('"deck:4 Sciences::Medicine"')
cnt=collections.Counter(); ch=[]
for nid in nids:
    n=col.get_note(nid); u=unit(n.tags)
    new=[t for t in n.tags if not t.startswith('unit::')]+['unit::'+u, 'course::medicine']
    new=sorted(set(new))
    if sorted(n.tags)!=new: n.tags=new; ch.append(n)
    cnt[u]+=1
col.update_notes(ch)
cards=[col.get_card(c) for c in col.find_cards('"deck:4 Sciences::Medicine" is:new')]
order=['Med0','Med1','Med2','Med3','Med4','Med5','Med6']
cards.sort(key=lambda c:(order.index(next(t[6:] for t in c.note().tags if t.startswith('unit::'))), sysk(c.note().tags), c.due))
for i,c in enumerate(cards): c.due=i
col.update_cards(cards)
newby=collections.Counter(next(t[6:] for t in c.note().tags if t.startswith('unit::')) for c in cards)
result={'notes':len(nids),'tagged_changed':len(ch),'units':dict(sorted(cnt.items())),'new_cards':len(cards),'new_by_unit':dict(sorted(newby.items())),'head':[cards[i].note().fields[0][:50] for i in (0,1)]}
