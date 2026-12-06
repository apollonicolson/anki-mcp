# Rewrite flat tags by regex, scoped by deck. Results are lowercased.
# params: {"path": json} or {"scopes": {"<deck search>": [[regex, replacement], ...]}}
#   regex is full-matched against each tag; replacement is a re template; "" drops the tag.
#   First matching rule wins; unmatched tags are kept as they are.
import json, re

if "path" in params:
    params = json.load(open(params["path"]))

changed = 0
counts = {}
for scope, rules in params["scopes"].items():
    compiled = [(re.compile(rx), rep) for rx, rep in rules]
    notes = []
    for nid in col.find_notes(scope):
        n = col.get_note(nid)
        new = []
        for t in n.tags:
            for rx, rep in compiled:
                m = rx.fullmatch(t)
                if m:
                    t2 = m.expand(rep).lower() if rep else ""
                    counts[rx.pattern] = counts.get(rx.pattern, 0) + 1
                    break
            else:
                t2 = t
            if t2 and t2 not in new:
                new.append(t2)
        if sorted(new) != sorted(n.tags):
            n.tags = new
            notes.append(n)
    col.update_notes(notes)
    changed += len(notes)

result = {"notes_changed": changed, "rule_hits": counts}
