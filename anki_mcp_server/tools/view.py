"""Read-only browser view of the collection: /view on the MCP port.

viewer_http.py owns the routes and calls the one handler here, which runs on the
main thread. Cards go through Anki's renderer. `at` reads a snapshot or a
speculated value instead of the live collection, to look at a batch before it
is applied.
"""
import html
import os
import re
from collections import Counter

from ..handler_registry import register_handler
from .base import ToolError, col
from .history import _snap_root

PAGE_MAX = 200
_other = {}  # at most one opened snapshot: {name: Collection}
_overview = {}  # {(path, mod): value}, newest only


def _collection(at):
    if not at:
        live = col()
        if live is None:
            raise ToolError("Collection not loaded", hint="Open a profile in Anki first")
        return live
    if not re.fullmatch(r"[\w.-]+", at) or at.startswith("."):
        raise ToolError(f"Bad snapshot name: {at}")
    if at not in _other:
        from anki.collection import Collection
        path = os.path.join(_snap_root(), at, "collection.anki2")
        if not os.path.isfile(path):
            raise ToolError(f"No such snapshot: {at}")
        close_snapshot()
        _other[at] = Collection(path)
    return _other[at]


def close_snapshot():
    while _other:
        _other.popitem()[1].close()


def _text(s):
    s = re.sub(r"(?is)<(style|script).*?</\1>", "", s)
    s = re.sub(r"\[sound:[^\]]*\]", " ", s)
    s = re.sub(r"\{\{c\d+::(.*?)(::.*?)?\}\}", r"\1", s, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def overview(at=None):
    c = _collection(at)
    key = (c.path, c.mod, c.db.scalar("select max(mod) from notes"), c.db.scalar("select count() from cards"))
    if key in _overview:
        return _overview[key]
    cards = {d: (n, s, new) for d, n, s, new in c.db.execute(
        "select did, count(), sum(queue=-1), sum(type=0) from cards group by did")}
    kinds = dict(c.db.execute("select mid, count() from notes group by mid"))
    decks = [{"name": d.name, "cards": cards.get(d.id, (0, 0, 0))[0],
              "suspended": cards.get(d.id, (0, 0, 0))[1], "new": cards.get(d.id, (0, 0, 0))[2]}
             for d in c.decks.all_names_and_ids()]
    types = [{"id": t.id, "name": t.name, "notes": kinds.get(t.id, 0)} for t in c.models.all_names_and_ids()]
    types.sort(key=lambda t: -t["notes"])
    root = _snap_root()
    specs = sorted((d for d in os.listdir(root) if d.startswith("spec-")), reverse=True)[:10]
    _overview.clear()
    _overview[key] = {"decks": decks, "types": types, "specs": specs, "at": at, "notes": sum(kinds.values())}
    return _overview[key]


def _changed(c):
    """Notes in c that the live collection lacks or holds in another version."""
    live = dict(col().db.execute("select id, mod from notes"))
    return [n for n, mod in c.db.execute("select id, mod from notes order by id") if live.get(n) != mod]


def notes(q="", offset=0, limit=50, order="study", at=None):
    c = _collection(at)
    offset, limit = max(0, int(offset)), min(int(limit), PAGE_MAX)
    if q.strip() == "changed" and at:
        ids = _changed(c)
    else:
        ids = list(c.find_notes(q))
    if order == "newest":
        ids.sort(reverse=True)
    elif order == "study" and ids:
        # New cards in queue order, then everything already studied, then suspended.
        rank = {n: i for i, n in enumerate(c.db.list(
            f"select nid from cards where nid in ({','.join(map(str, ids))}) "
            "group by nid order by min(queue=-1), min(type<>0), min(did), min(due), nid"))}
        ids.sort(key=lambda n: rank.get(n, len(rank)))
    out = []
    for nid in ids[offset:offset + limit]:
        n = c.get_note(nid)
        fields = [t for t in map(_text, n.fields) if t]
        cards = n.cards()
        out.append({"id": nid, "title": (fields or ["(no text)"])[0][:160], "sub": (fields[1] if len(fields) > 1 else "")[:160],
                    "type": n.note_type()["name"], "deck": c.decks.name(cards[0].did) if cards else "",
                    "cards": [{"id": k.id, "ord": k.ord} for k in cards],
                    "suspended": bool(cards) and all(k.queue == -1 for k in cards)})
    return {"total": len(ids), "offset": offset, "notes": out}


def note(id, at=None):
    c = _collection(at)
    n = c.get_note(int(id))
    nt = n.note_type()
    kind = {0: "new", 1: "learning", 2: "review", 3: "relearning"}
    cards = []
    for k in n.cards():
        cards.append({"id": k.id, "template": k.template()["name"], "deck": c.decks.name(k.did),
                      "state": "suspended" if k.queue == -1 else kind.get(k.type, "?"),
                      "reviews": k.reps, "lapses": k.lapses, "interval": k.ivl})
    return {"id": n.id, "type": nt["name"], "type_id": nt["id"], "tags": n.tags, "cards": cards,
            "fields": [{"name": k, "value": v} for k, v in n.items()]}


def notetype(id, at=None):
    c = _collection(at)
    m = c.models.get(int(id))
    if not m:
        raise ToolError(f"No note type {id}")
    return {"id": m["id"], "name": m["name"], "css": m["css"], "fields": [f["name"] for f in m["flds"]],
            "notes": c.models.use_count(m),
            "templates": [{"name": t["name"], "front": t["qfmt"], "back": t["afmt"]} for t in m["tmpls"]]}


def samples(at=None):
    """One card per note type and template in use, for looking at the styling side by side."""
    c = _collection(at)
    rows = c.db.execute("select n.mid, c.ord, min(c.id), count() from cards c join notes n on n.id = c.nid "
                        "group by n.mid, c.ord order by count() desc")
    out = []
    for mid, ord_, cid, count in rows:
        m = c.models.get(mid)
        tmpls = m["tmpls"]
        out.append({"type": m["name"], "type_id": mid, "card": cid, "count": count,
                    "template": tmpls[ord_]["name"] if m["type"] == 0 and ord_ < len(tmpls) else f"Cloze {ord_ + 1}"})
    return {"samples": out}


def card(id, side="answer", at=None):
    """Rendered HTML of one side, with audio and type-in boxes made visible."""
    c = _collection(at)
    k = c.get_card(int(id))
    out = k.render_output()
    back = side == "answer"
    body = k.answer() if back else k.question()
    tags = {"q": out.question_av_tags, "a": out.answer_av_tags}

    def play(m):
        tag = tags[m[1]][int(m[2])]
        name = getattr(tag, "filename", None)
        if name is None:
            return '<span class="replay-button" title="Read aloud by Anki">&#128264;</span>'
        return (f'<a class="replay-button" href="#" title="{html.escape(name, quote=True)}" '
                f'data-sound="{html.escape(name, quote=True)}">&#9654;</a>')

    body = re.sub(r"\[anki:play:(q|a):(\d+)\]", play, body)
    body = re.sub(r"\[\[type:[^\]]+\]\]", '<input id="typeans" placeholder="typed answer">', body)
    return {"body": c.media.escape_media_filenames(body), "ord": k.ord, "media": col().media.dir()}


def media_dir():
    return {"dir": col().media.dir()}


def open_in_anki(id):
    import aqt
    aqt.dialogs.open("Browser", aqt.mw).search_for(f"nid:{int(id)}")
    return {"ok": True}


OPS = {f.__name__: f for f in (overview, notes, note, notetype, samples, card, media_dir, open_in_anki)}


def handle(op, args=None):
    try:
        return OPS[op](**(args or {}))
    except ToolError as e:
        return {"error": e.message}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


register_handler("view-http", handle)


def url(query="", note_id=None, at=None, mode=None):
    """Address of the view, for the `anki {cmd:"view"}` command."""
    from urllib.parse import urlencode
    from aqt import mw
    port = (mw.addonManager.getConfig(__package__.split(".")[0]) or {}).get("http_port", 3141)
    state = {k: v for k, v in (("q", query), ("note", note_id), ("at", at), ("mode", mode)) if v}
    return f"http://127.0.0.1:{port}/view/" + ("#" + urlencode(state) if state else "")


def _install_live():
    """After reload-tools: put the current routes on the running server."""
    import importlib
    import sys
    from .. import viewer_http
    root = sys.modules.get(__package__.split(".")[0])
    server = getattr(getattr(root, "_connection_manager", None), "_server", None)
    live = getattr(server, "_uvicorn", None)
    if live is not None:
        importlib.reload(viewer_http).install(live.config.app, server._call_main_thread)


_install_live()
