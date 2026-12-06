# Tag PPL notes by jurisdiction: ppl::jur::us, ppl::jur::ca, else ppl::jur::general.
# Deck decides first (whole-deck jurisdiction), then wording and tags for mixed decks.
# Re-runnable: clears earlier ppl::jur tags first.
import re, html
US_DECKS = ("FARs", "AIM", "NTSB Rules", "FAA Private Pilot Airplane Knowledge")
CA_DECKS = ("Air Law", "PSTAR", "Flight Training")
us = re.compile(r"\b(FARs?|14 CFR|49 CFR|CFR|FAA|AIM|NTSB|TSA|Part (?:61|91|141|43|830)|sectional chart|AC 00|FAA-H)\b", re.I)
ca = re.compile(r"\b(Transport Canada|Nav ?Canada|CARs?|Standard 42\d|PSTAR|TC AIM|CFS)\b", re.I)
root = "Law::g. PPL"
counts = {"us": 0, "ca": 0, "general": 0}
groups = {k: [] for k in counts}
for nid in col.find_notes('"deck:%s"' % root):
    note = col.get_note(nid)
    deck = col.decks.name(note.cards()[0].did)
    leaf = deck[len(root) + 2:] if deck != root else ""
    # Existing tags (AIM, FAR, 5-4-25 AIM) name the source; the text often does not.
    own = [t for t in note.tags if not t.startswith("ppl::jur::")]
    text = html.unescape(re.sub(r"<[^>]+>", " ", " ".join(note.fields + own)))
    if leaf in US_DECKS: j = "us"
    elif leaf in CA_DECKS: j = "ca"
    elif ca.search(text): j = "ca"
    elif us.search(text): j = "us"
    else: j = "general"
    groups[j].append(nid)
col.tags.bulk_remove(sum(groups.values(), []), "ppl::jur::us ppl::jur::ca ppl::jur::general")
for j, nids in groups.items():
    if nids:
        col.tags.bulk_add(nids, "ppl::jur::" + j)
    counts[j] = len(nids)
result = counts
