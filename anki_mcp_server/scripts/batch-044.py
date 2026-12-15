# Batch 044: fold small note types into QA, QA Typed and Term; delete empty non-stock types.
# Each plan entry: source type, target type, {target field: source field}, and fields to fold first.

def by(name):
    return col.models.by_name(name)


def fold(m, into, fallback=None, prefix_from=None):
    """Before the move: fill `into` from `fallback` where it is empty, or put `prefix_from` in front of it."""
    for nid in col.find_notes(f'mid:{m["id"]}'):
        n = col.get_note(nid)
        changed = False
        if fallback and not n[into].strip() and n[fallback].strip():
            n[into], changed = n[fallback], True
        if prefix_from and n[prefix_from].strip():
            n[into], changed = f'{n[into]}<div class=hint>{n[prefix_from]}</div>', True
        if changed:
            col.update_note(n)


PLAN = [
    ('Basic', 'QA', {'Front': 'Front', 'Back': 'Back', 'Why': 'Notes'}),
    ('Basic-Image', 'QA', {'Front': 'Front', 'Back': 'Back', 'Source': 'Reference'}),
    ('PA USUHS Basic-f63d3', 'QA', {'Front': 'Front', 'Back': 'Extra notes'}),
    ('cloze test', 'QA', {'Front': 'Front', 'Back': 'Back', 'Why': 'Front 2'}),
    ('Basic (type in the answer)+', 'QA Typed', {'Front': 'Front', 'Back': 'Back'}),
    ('Basic (type in the answer)', 'QA Typed', {'Front': 'Front', 'Back': 'Back'}),
    ('Deliverance Text', 'QA Typed', {'Front': 'Front', 'Back': 'Back'}),
    ('Typing', 'QA Typed', {'Front': 'Front', 'Back': 'Acrostic', 'Why': 'Back'}),
    ('One Line Typing Code Answer', 'QA Typed', {'Front': 'Question', 'Back': 'Answer', 'Why': 'Explanation'}),
    ('Multi-line Typed Answer w/Extras', 'QA Typed', {'Front': 'Front', 'Back': 'Back', 'Why': 'Extra'}),
    ('PA USUHS Basic (optional reversed card)+', 'Term', {'Term': 'Front', 'Definition': 'Back', 'Reverse': 'Add Reverse'}),
]
STOCK = {'Basic', 'Basic (and reversed card)', 'Basic (optional reversed card)', 'Basic (type in the answer)', 'Cloze', 'Image Occlusion'}

hint = by('QA Typed')
# The answer side repeated the whole front, typing box included, so the box showed twice (batch 043).
t = hint['tmpls'][0]
t['afmt'] = t['afmt'].replace('{{FrontSide}}', '{{Front}}', 1)
col.models.update_dict(hint)
hint = by('QA Typed')
if '.hint' not in hint['css']:
    hint['css'] += '\n.hint { opacity: .65; font-size: .85em; margin-top: .4em; }\n'
    col.models.update_dict(hint)
qa = by('QA')
if '.hint' not in qa['css']:
    qa['css'] += '\n.hint { opacity: .65; font-size: .85em; margin-top: .4em; }\n'
    col.models.update_dict(qa)

if by('Basic-Image'):
    m = by('Basic-Image')
    fold(m, 'Front', fallback='Front Text')
    fold(m, 'Back', fallback='Back Text')
if by('One Line Typing Code Answer'):
    fold(by('One Line Typing Code Answer'), 'Question', prefix_from='Type Hint')

moved = {}
for src_name, dst_name, fmap in PLAN:
    src, dst = by(src_name), by(dst_name)
    if not src:
        continue
    nids = col.find_notes(f'mid:{src["id"]}')
    if not nids:
        continue
    info = col.models.change_notetype_info(old_notetype_id=src['id'], new_notetype_id=dst['id'])
    req = info.input
    src_idx = {f['name']: i for i, f in enumerate(src['flds'])}
    del req.new_fields[:]
    req.new_fields.extend(src_idx[fmap[f['name']]] if f['name'] in fmap else -1 for f in dst['flds'])
    if len(src['tmpls']) == len(dst['tmpls']) or dst['type'] == 0:
        del req.new_templates[:]
        req.new_templates.extend(i if i < len(src['tmpls']) else -1 for i in range(len(dst['tmpls'])))
    req.note_ids.extend(nids)
    col.models.change_notetype_of_notes(req)
    moved[src_name] = len(nids)

deleted = []
for m in col.models.all_names_and_ids():
    if m.name in STOCK:
        continue
    if not col.find_notes(f'mid:{m.id}'):
        col.models.remove(m.id)
        deleted.append(m.name)

result = {'moved': moved, 'deleted': deleted, 'types_left': len(col.models.all_names_and_ids())}
