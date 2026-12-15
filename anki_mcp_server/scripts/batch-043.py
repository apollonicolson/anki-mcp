# Batch 043: fixes found by comparing old and new rendering of the merged note types.
# params: {file}, a JSON file of the note ids of each old note type, read from the 22 Sep 2026 backup.
import json
ids = json.load(open(params['file']))

# Term: a question line above each side, restored for the four types that had one.
term = col.models.by_name('Term')
names = [f['name'] for f in term['flds']]
for name in ('Ask', 'Ask back'):
    if name not in names:
        col.models.add_field(term, col.models.new_field(name))
fwd, rev = term['tmpls']
if '{{#Ask}}' not in fwd['qfmt']:
    fwd['qfmt'] = '{{#Ask}}<div class=ask>{{Ask}}</div>{{/Ask}}' + fwd['qfmt']
if '{{#Ask back}}' not in rev['qfmt']:
    rev['qfmt'] = rev['qfmt'].replace('{{#Reverse}}', '{{#Reverse}}{{#Ask back}}<div class=ask>{{Ask back}}</div>{{/Ask back}}', 1)
term['css'] = term['css'].replace('.answer { font-weight: 600; }', '.answer { }')
if '.ask {' not in term['css']:
    term['css'] += '\n.ask { opacity: .65; margin-bottom: .3em; }\n'
col.models.update_dict(term)

asks = {'Abbreviation': ('What does this stand for?', 'What is the abbreviation for'),
        'Definition': ('Define', 'What is the name for'),
        'FAR Section': ('FAR Part', 'FAR Part which describes'),
        'NameThatThing': ('What is this?', 'What does this look like?')}
filled = 0
for old, (a, b) in asks.items():
    for nid in ids[old]:
        try:
            n = col.get_note(nid)
        except Exception:
            continue
        if n.note_type()['name'] != 'Term':
            continue
        n['Ask'], n['Ask back'] = a, b
        col.update_note(n)
        filled += 1

# QA: regular-weight answers, inline code in a tinted box (as the old .code class showed it).
qa = col.models.by_name('QA')
qa['css'] = qa['css'].replace('.answer { font-weight: 600; }', '.answer { }')
if 'div.code {' not in qa['css']:
    qa['css'] += ('\ncode, div.code { background: rgba(127,127,127,.12); border-radius: 4px; padding: .05em .3em; }'
                  '\ndiv.code { display: inline-block; font-family: ui-monospace, Menlo, monospace; font-size: .85em; text-align: left; }\n')
col.models.update_dict(qa)

# QA Typed: QA with a typing box, for the typed-answer notes merged into QA by mistake.
typed = col.models.by_name('QA Typed')
if typed is None:
    typed = col.models.copy(qa, add=False)
    typed['name'] = 'QA Typed'
    t = typed['tmpls'][0]
    t['qfmt'] = t['qfmt'].replace('{{Front}}', '{{Front}}\n{{type:Back}}', 1)
    t['afmt'] = t['afmt'].replace('<div class=answer>{{Back}}</div>', '{{type:Back}}', 1)
    col.models.add_dict(typed)
    typed = col.models.by_name('QA Typed')
move = []
for old in ('Basic (type in the answer)++', 'Basic Multi-line Typed Answer'):
    for nid in ids[old]:
        try:
            if col.get_note(nid).note_type()['name'] == 'QA':
                move.append(nid)
        except Exception:
            pass
if move:
    info = col.models.change_notetype_info(old_notetype_id=qa['id'], new_notetype_id=typed['id'])
    req = info.input
    req.note_ids.extend(move)
    col.models.change_notetype_of_notes(req)

# ProbStatPrecalc: the old card asked with the Back field; swap so the history fits the direction again.
swapped = 0
for nid in ids['ProbStatPrecalc']:
    try:
        n = col.get_note(nid)
    except Exception:
        continue
    if n.note_type()['name'] == 'QA':
        n['Front'], n['Back'] = n['Back'], n['Front']
        col.update_note(n)
        swapped += 1

# Medical suffixes: the labels the old card printed.
labelled = 0
for nid in ids['Ling. Medical suffixes']:
    try:
        n = col.get_note(nid)
    except Exception:
        continue
    if n.note_type()['name'] != 'QA':
        continue
    if n['Back'] and not n['Back'].startswith('Meaning:'):
        n['Back'] = 'Meaning: ' + n['Back']
    if n['Example'] and not n['Example'].startswith('Example:'):
        n['Example'] = 'Example: ' + n['Example']
    col.update_note(n)
    labelled += 1

result = {'term_asks': filled, 'typed_moved': len(move), 'swapped': swapped, 'labelled': labelled}
