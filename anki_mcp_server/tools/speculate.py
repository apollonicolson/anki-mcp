"""Speculative transactions - Datomic's d/with for an Anki collection.

A snapshot opens as a fully independent Collection: real backend, real card
generation, real business logic. Applying operations to that copy yields an
alternate database *value* you can query and diff. Dry-run reports intent; this
produces a result.

Run OUT OF PROCESS, deliberately. Speculating inside Anki's process works, but a
schema-modifying op there calls mod_schema(), which reaches the GUI and warns the
user that a full re-upload is required - a warning about the live collection that
is false, because only the copy changed. A subprocess also means a crash during
speculation cannot take Anki down, and no second Rust backend lives in Anki's heap.

Measured: opening a 145k-note snapshot as a Collection takes ~2 ms.
"""
import json
import os
import subprocess
import sys
import time

from .base import T, ToolError
from .history import _reflink, _snap_root, snapshot_create

OPS = ("tag", "untag", "retype")
TIMEOUT_SECONDS = 900

# Driver executed by Anki's bundled interpreter, never by the host python.
_DRIVER = r'''
import json, sys
from anki.collection import Collection

payload = json.loads(sys.argv[1])
col = Collection(payload["path"])
applied = []
try:
    if payload.get("script"):
        scope = {"col": col, "params": payload.get("params") or {}, "result": None}
        exec(compile(payload["script"], "<script>", "exec"), scope)
        applied.append({"op": "script", "result": scope["result"]})
    for op in payload.get("ops") or []:
        kind = op.get("op")
        ids = [int(i) for i in op.get("ids") or []]
        if not ids and op.get("query"):
            ids = col.find_notes(op["query"])
        if not ids:
            applied.append({"op": kind, "matched": 0, "note": "no notes matched"})
            continue
        if kind == "tag":
            col.tags.bulk_add(ids, " ".join(op.get("tags", [])))
            applied.append({"op": kind, "matched": len(ids), "tags": op.get("tags", [])})
        elif kind == "untag":
            col.tags.bulk_remove(ids, " ".join(op.get("tags", [])))
            applied.append({"op": kind, "matched": len(ids), "tags": op.get("tags", [])})
        elif kind == "retype":
            target = col.models.by_name(op.get("to") or "")
            if target is None:
                raise ValueError("retype requires a valid 'to' notetype: %r" % op.get("to"))
            source = col.models.get(col.models.get_single_notetype_of_notes(ids))
            if len(source["flds"]) != len(target["flds"]):
                raise ValueError(
                    "field count differs: %s has %d, %s has %d"
                    % (source["name"], len(source["flds"]), target["name"], len(target["flds"])))
            fmap = {f["ord"]: f["ord"] for f in source["flds"]}
            cmap = {t["ord"]: t["ord"] for t in source["tmpls"][:len(target["tmpls"])]}
            col.models.change(source, ids, target, fmap, cmap)
            applied.append({"op": kind, "matched": len(ids),
                            "from": source["name"], "to": target["name"]})
        else:
            raise ValueError("unknown speculative op: %r" % kind)
    result = {"ok": True, "applied": applied,
              "notes": col.note_count(), "cards": col.card_count()}
except Exception as e:
    result = {"ok": False, "error": "%s: %s" % (type(e).__name__, e), "applied": applied}
finally:
    col.close()
print("---RESULT---" + json.dumps(result, default=str))
'''


def _anki_runtime() -> tuple:
    """(interpreter, app_packages) for Anki's bundled Python.

    Derived from the installed anki package, never from sys.executable - inside
    Anki that is the launcher binary, and running it would start a second Anki.
    """
    import anki

    # anki.__file__ is None in the bundled build, so locate the package directory
    # via its search path, falling back to scanning sys.path.
    app_packages = None
    for candidate in list(getattr(anki, "__path__", []) or []):
        if os.path.isdir(candidate):
            app_packages = os.path.dirname(candidate)
            break
    if app_packages is None:
        for entry in sys.path:
            if entry and os.path.isdir(os.path.join(entry, "anki")):
                app_packages = entry
                break
    if app_packages is None:
        raise ToolError("could not locate Anki's app_packages directory")

    resources = os.path.dirname(app_packages)
    # Linux/Windows bundle python/ beside app_packages; macOS embeds a framework.
    for bin_dir in (os.path.join(resources, "python", "bin"),
                    os.path.join(os.path.dirname(resources), "Frameworks",
                                 "Python.framework", "Versions", "Current", "bin")):
        if not os.path.isdir(bin_dir):
            continue
        candidates = sorted(
            (f for f in os.listdir(bin_dir) if f.startswith("python3.") and "-config" not in f and "intel64" not in f),
            reverse=True,
        )
        for name in candidates:
            path = os.path.join(bin_dir, name)
            if os.access(path, os.X_OK):
                return path, app_packages
    raise ToolError(
        "Anki's bundled interpreter not found",
        hint=f"looked beside {app_packages}; speculation needs it to run out of process",
    )


def _fork(base: str, label: str) -> tuple:
    """Reflink a base snapshot into a new speculative value; return (name, base)."""
    if base in ("now", "live"):
        base = snapshot_create(label="specbase")["snapshot"]
    src = os.path.join(_snap_root(), base, "collection.anki2")
    if not os.path.isfile(src):
        raise ToolError(f"No such snapshot: {base}", hint="Use snapshot-list")

    safe = "".join(c for c in label if c.isalnum() or c in "-_")[:32] or "spec"
    name = time.strftime("spec-%Y%m%d-%H%M%S") + f"{int(time.time() * 1000) % 1000:03d}-" + safe
    dest = os.path.join(_snap_root(), name)
    os.makedirs(dest, exist_ok=True)
    _reflink(src, os.path.join(dest, "collection.anki2"))
    return name, base


SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts")


def load_script(script: str = None, name: str = None) -> str:
    """Inline source, or a saved script from scripts/<name>.py."""
    if name:
        path = os.path.join(SCRIPTS_DIR, os.path.basename(name) + ".py")
        if not os.path.isfile(path):
            saved = sorted(f[:-3] for f in os.listdir(SCRIPTS_DIR) if f.endswith(".py"))
            raise ToolError(f"No saved script: {name}", hint=f"one of {saved}")
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    return script


def speculate(base: str = "now", ops: list = None, label: str = "spec", script: str = None,
              params: dict = None):
    """Produce an alternate collection value without touching the live collection.

    The result name feeds straight into anki {cmd:"diff"} or {cmd:"query", as_of:}.
    Schema-modifying ops (retype) are safe here: only the copy is marked for full
    upload, which is exactly what you want to inspect before committing.
    """
    if not ops and not script:
        raise ToolError("speculate requires ops or a script",
                        hint=f"ops are {OPS}, each with ids or query; a script gets `col` and sets `result`")
    for op in ops or []:
        if op.get("op") not in OPS:
            raise ToolError(f"Unknown speculative op: {op.get('op')}", hint=f"one of {OPS}")

    name, resolved_base = _fork(base, label)
    path = os.path.join(_snap_root(), name, "collection.anki2")
    interpreter, app_packages = _anki_runtime()

    env = dict(os.environ, PYTHONPATH=app_packages)
    started = time.time()
    proc = subprocess.run(
        [interpreter, "-c", _DRIVER,
         json.dumps({"path": path, "ops": ops, "script": script, "params": params})],
        capture_output=True, text=True, env=env, timeout=TIMEOUT_SECONDS,
    )
    marker = proc.stdout.rfind("---RESULT---")
    if proc.returncode != 0 or marker < 0:
        raise ToolError(
            f"speculation subprocess failed ({proc.returncode})",
            hint=(proc.stderr or proc.stdout)[-400:],
            discarded_value=name,
        )
    result = json.loads(proc.stdout[marker + len("---RESULT---"):])
    if not result.get("ok"):
        raise ToolError(f"speculation failed: {result.get('error')}", discarded_value=name)

    return {
        "value": name,
        "base": resolved_base,
        "applied": result["applied"],
        "notes": result["notes"],
        "cards": result["cards"],
        "duration_ms": round((time.time() - started) * 1000, 1),
        "isolation": "subprocess",
        "next": [f'anki {{"cmd":"diff","a":"{resolved_base}","b":"{name}"}}',
                 *([f'anki {{"cmd":"apply","base":"{resolved_base}","value":"{name}", <same script/name and params>}}']
                   if script else []),
                 f'anki {{"cmd":"query","as_of":"{name}","sql":"SELECT ..."}}'],
        "note": "speculative value only; the live collection was never opened",
    }


def apply(base: str, value: str, script: str, params: dict = None):
    """Run a speculated script on the live collection, guarded both sides.

    Before: live notes must still equal `base`, or the speculation is stale.
    During: the notes the speculation changed are declared to the journal, so
    journal-revert can undo field and tag edits.
    After: live notes must equal `value`; new notes count by number, since their
    ids are timestamps and cannot match.
    """
    from . import _journal
    from .base import col, mw
    from .timetravel import snapshot_diff

    if not script:
        raise ToolError("apply requires the script that was speculated")
    drift = snapshot_diff(base, "now", limit=20)
    rollback = drift["b"]
    if drift["added"] or drift["removed"] or drift["changed"]:
        raise ToolError("live collection moved since the speculation's base",
                        hint="speculate again from now", drift=drift)

    plan = snapshot_diff(base, value, limit=10_000_000)
    _journal.declare_targets(col(), plan["changed_sample"])

    window = mw()
    window.requireReset()
    try:
        scope = {"col": col(), "params": params or {}, "result": None}
        exec(compile(script, "<script>", "exec"), scope)
    finally:
        window.maybeReset()

    after = snapshot_diff(value, "now", limit=20)
    # New decks and notetypes get new ids live, so compare through their names.
    # Added notes get new timestamp ids too: each shows once on either side.
    notes_match = (_rows(value, NOTES_BY_NAME) == _rows(after["b"], NOTES_BY_NAME)
                   if not plan["added"] else
                   after["added"] == plan["added"] == after["removed"])
    cards_sql = CARDS_BY_NAME if not plan["added"] else CARDS_BY_STATE
    cards_match = sorted(_rows(value, cards_sql)) == sorted(_rows(after["b"], cards_sql))
    matches = notes_match and cards_match
    return {
        "applied": True,
        "matches_speculation": matches,
        "planned": {k: plan[k] for k in ("added", "removed", "changed")},
        "result": scope["result"],
        "rollback": rollback,
        "notes_match": notes_match,
        "cards_match": cards_match,
        **({} if matches else {
            "divergence": after,
            "hint": f"journal-revert this txid for field/tag edits; snapshot-restore-plan {rollback} for the rest",
        }),
    }


NOTES_BY_NAME = ("select n.id, n.flds, n.tags, m.name from notes n "
                 "join notetypes m on m.id = n.mid order by n.id")
CARDS_BY_NAME = ("select c.id, d.name, c.queue, c.type, c.due, c.ivl from cards c "
                 "join decks d on d.id = c.did order by c.id")
# Added cards get new ids live, so compare them without ids.
CARDS_BY_STATE = ("select d.name, c.ord, c.queue, c.type, c.due, c.ivl, c.reps from cards c "
                  "join decks d on d.id = c.did")


def _rows(snapshot: str, sql: str) -> list:
    from .timetravel import _connect, _resolve

    con = _connect(_resolve(snapshot)[0])
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()
