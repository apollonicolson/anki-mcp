# Read-only: embed non-Library notes from a snapshot, find cross-deck semantic twins.
import sqlite3, sys, re, html, json, numpy as np
from model2vec import StaticModel
db, model_name, out = sys.argv[1], sys.argv[2], sys.argv[3]
c = sqlite3.connect(f"file:{db}?immutable=1", uri=True)
c.create_collation("unicase", lambda a, b: (a.casefold() > b.casefold()) - (a.casefold() < b.casefold()))
rows = c.execute("""select n.id, replace(d.name, char(31), '::'), n.flds from notes n
  join (select nid, min(did) did from cards group by nid) x on x.nid = n.id
  join decks d on d.id = x.did""").fetchall()
clean = re.compile(r"<[^>]+>|\[sound:[^\]]+\]|&nbsp;|\{\{c\d+::|\}\}")
ids, decks, texts = [], [], []
for nid, deck, flds in rows:
    if deck.startswith("Library::"): continue
    parts = [re.sub(r"\s+", " ", html.unescape(clean.sub(" ", f))).strip() for f in flds.split("\x1f")]
    parts = [re.sub(r"\S+\.(mp3|ogg|wav|png|jpe?g|gif|svg)\b", " ", f).strip() for f in parts]
    t = " ; ".join(f for f in parts if f)
    if len(re.findall(r"[^\W\d_]{2,}", t)) < 4: continue  # needs real words, not ids or images
    ids.append(nid); decks.append(deck); texts.append(t[:600])
m = StaticModel.from_pretrained(model_name)
E = m.encode(texts).astype(np.float32)
E /= np.linalg.norm(E, axis=1, keepdims=True) + 1e-9
deck_arr = np.array(decks)
pairs = []
for s in range(0, len(E), 2048):
    S = E[s:s+2048] @ E.T
    for i in range(S.shape[0]):
        S[i, :s+i+1] = -1  # upper triangle only
    r, cidx = np.nonzero(S >= 0.80)
    for a, b in zip(r + s, cidx):
        pairs.append((int(a), int(b), float(S[a - s, b])))
json.dump({"ids": ids, "decks": decks, "texts": texts, "pairs": pairs}, open(out, "w"))
print(len(ids), "notes,", len(pairs), "pairs >= 0.80")
