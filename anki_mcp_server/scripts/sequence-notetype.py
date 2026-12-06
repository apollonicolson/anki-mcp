# Create (or update) the Sequence note type for memorisation.
# Fields: Title, Reference, Position, Context, Line, Full, Audio, Source.
# Card 1 "Next line": Context shown, Line recalled. Generated only when Line is filled.
# Card 2 "Recite": Title and Reference shown, Full recalled. Generated only when Full is filled.
name = params.get("name", "Sequence")
fields = ["Title", "Reference", "Position", "Context", "Line", "Full", "Audio", "Source"]

css = """
.card { font-family: "Iowan Old Style", "Palatino", Georgia, serif; font-size: 22px;
        line-height: 1.5; text-align: left; max-width: 38em; margin: 0 auto; padding: 1em;
        color: #222; background: #fbfaf7; }
.nightMode .card, .card.nightMode { color: #e8e6e1; background: #1e1e1c; }
.title { font-size: 0.75em; opacity: 0.65; margin-bottom: 0.8em; }
.context { opacity: 0.6; }
.prompt { margin-top: 0.6em; font-style: italic; opacity: 0.7; }
.answer { margin-top: 0.4em; padding: 0.4em 0.6em; background: rgba(120,140,170,0.14); }
.full { white-space: pre-line; }
.source { font-size: 0.65em; opacity: 0.5; margin-top: 1.5em; }
"""

templates = [
    ("Next line", "Line",
     """<div class="title">{{Title}}{{#Reference}} · {{Reference}}{{/Reference}}</div>
<div class="context">{{Context}}</div>
<div class="prompt">next line?</div>""",
     """{{FrontSide}}
<div class="answer">{{Line}}</div>
{{Audio}}
{{#Source}}<div class="source">{{Source}}</div>{{/Source}}"""),
    ("Recite", "Full",
     """<div class="title">{{Title}}{{#Reference}} · {{Reference}}{{/Reference}}</div>
<div class="prompt">Recite it whole.</div>""",
     """{{FrontSide}}
<div class="answer full">{{Full}}</div>
{{Audio}}
{{#Source}}<div class="source">{{Source}}</div>{{/Source}}"""),
]

mm = col.models
m = mm.by_name(name)
created = m is None
if created:
    m = mm.new(name)
    for f in fields:
        mm.add_field(m, mm.new_field(f))
    for tname, gate, q, a in templates:
        t = mm.new_template(tname)
        # Wrap the front in a conditional so the card exists only when its field is filled.
        t["qfmt"] = "{{#%s}}%s{{/%s}}" % (gate, q, gate)
        t["afmt"] = a
        mm.add_template(m, t)
    m["css"] = css
    m["sortf"] = 0
    mm.add(m)
else:
    m["css"] = css
    for (tname, gate, q, a), t in zip(templates, m["tmpls"]):
        t["qfmt"] = "{{#%s}}%s{{/%s}}" % (gate, q, gate)
        t["afmt"] = a
    mm.save(m)

result = {"notetype": name, "created": created, "fields": [f["name"] for f in mm.by_name(name)["flds"]]}
