# Build memorisation cards from plain-text files: one card per line ("next line?",
# with the previous lines as context) and one card per verse ("recite").
# params: {"deck": str, "notetype": "QA", "tags": [str],
#          "texts": [{"path": str, "title": str, "tag": str, "verse_size": int (optional)}],
#          "context": 2}
# A blank line separates verses. verse_size joins that many blocks into one verse.
import re

deck_id = col.decks.id(params["deck"])
model = col.models.by_name(params.get("notetype", "QA"))
context = params.get("context", 2)
created = []


def read(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8", "mac_roman"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def add(front, back, tags, source):
    note = col.new_note(model)
    note["Front"], note["Back"] = front, back
    if "Source" in note:
        note["Source"] = source
    note.tags = list(tags)
    col.add_note(note, deck_id)
    created.append(note.id)


for t in params["texts"]:
    blocks = [b for b in re.split(r"\n\s*\n", read(t["path"])) if b.strip()]
    size = t.get("verse_size", 1)
    verses = ["\n".join(blocks[i:i + size]) for i in range(0, len(blocks), size)]
    tags = params.get("tags", []) + [t["tag"]]
    for vn, verse in enumerate(verses, 1):
        lines = [l.strip() for l in verse.splitlines() if l.strip()]
        head = f"<b>{t['title']}</b>, verse {vn}"
        for i, line in enumerate(lines):
            prev = lines[max(0, i - context):i]
            shown = "<br>".join(prev) if prev else "<i>(start of verse)</i>"
            add(f"{head}<br><br>{shown}<br>▸ next line?", line,
                tags + [f"seq::line::{vn:02d}-{i + 1:02d}"], t["title"])
        add(f"{head}<br><br>Recite the whole verse.", "<br>".join(lines),
            tags + [f"seq::verse::{vn:02d}"], t["title"])

result = {"notes_added": len(created), "deck": params["deck"]}
