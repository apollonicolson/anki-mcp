# Add Sequence and QA notes from a JSON file into one deck.
# params: {"path": "<json>"}; the JSON holds:
#   {"deck": str, "tags": [str],
#    "notes": [{"title", "reference", "position", "context", "line", "full", "source", "tags"}],  -> Sequence
#    "qa":    [{"front", "back", "why"?, "source"?, "tags"}]}                                    -> QA
# Re-running skips notes whose first field already exists in the deck (same note type).
import json

data = json.load(open(params["path"]))
deck_id = col.decks.id(data["deck"])
base_tags = data.get("tags", [])
seq_model = col.models.by_name("Sequence")
qa_model = col.models.by_name("QA")


def existing(model, field):
    q = f'"deck:{data["deck"]}" "note:{model["name"]}"'
    return {col.get_note(n).fields[0] + "|" + col.get_note(n)[field] for n in col.find_notes(q)}


seen_seq = existing(seq_model, "Position") | existing(seq_model, "Reference") if col.find_notes(f'"deck:{data["deck"]}"') else set()
seen_qa = {col.get_note(n)["Front"] for n in col.find_notes(f'"deck:{data["deck"]}" "note:QA"')}
added = skipped = 0

for s in data.get("notes", []):
    key = s["title"] + "|" + (s.get("position") or "")
    key2 = s["title"] + "|" + (s.get("reference") or "")
    if key in seen_seq and (not s.get("reference") or key2 in seen_seq):
        skipped += 1
        continue
    n = col.new_note(seq_model)
    n["Title"], n["Reference"], n["Position"] = s["title"], s.get("reference", ""), s.get("position", "")
    n["Context"], n["Line"], n["Full"] = s.get("context", ""), s.get("line", ""), s.get("full", "")
    n["Source"] = s.get("source", "")
    n.tags = base_tags + s.get("tags", [])
    col.add_note(n, deck_id)
    added += 1

for q in data.get("qa", []):
    if q["front"] in seen_qa:
        skipped += 1
        continue
    n = col.new_note(qa_model)
    n["Front"], n["Back"] = q["front"], q["back"]
    n["Why"], n["Source"] = q.get("why", ""), q.get("source", "")
    n.tags = base_tags + q.get("tags", [])
    col.add_note(n, deck_id)
    added += 1

result = {"added": added, "skipped": skipped, "deck": data["deck"]}
