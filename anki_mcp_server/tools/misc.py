"""Miscellaneous tools - sync, profiles, version."""
from .base import T, ToolError, col


_UPLOAD = {"state": None}


def _media(col):
    s = col.media_sync_status()
    return {"active": s.active, "progress": str(s.progress).strip()}


@T("sync", "Sync collection and media with AnkiWeb (media continues in the background; call again to see "
   "its progress). When AnkiWeb needs a one-way sync, upload=true replaces AnkiWeb's copy with this one: "
   "anything other devices did not sync first is lost, so the user must agree each time. Never downloads.")
def sync(upload: bool = False):
    from aqt import mw
    from anki.sync import SyncOutput
    auth = mw.pm.sync_auth()
    if not auth:
        raise ToolError("Not logged in to AnkiWeb", hint="Log in via Tools > Preferences > Sync")
    if _UPLOAD["state"] == "running":
        return {"status": "upload still running", "media": _media(mw.col)}
    output = mw.col.sync_collection(auth, False)
    need = SyncOutput.ChangesRequired.Name(output.required)
    if need in ("FULL_UPLOAD", "FULL_SYNC"):
        if not upload:
            return {"status": "one-way sync required", "required": need, "output": str(output),
                    "hint": "Sync the other devices first, ask the user, then call sync with upload=true"}
        import aqt.sync

        def done():
            _UPLOAD["state"] = "done"
            mw.col.sync_media(auth)

        _UPLOAD["state"] = "running"
        aqt.sync.full_upload(mw, output.server_media_usn, done)
        return {"status": "upload started", "hint": "Call sync again to see when it has finished"}
    if need == "FULL_DOWNLOAD":
        return {"status": "AnkiWeb wants a full download", "hint": "Not done from here: decide in Anki"}
    mw.col.sync_media(auth)
    return {"status": "synced", "last_upload": _UPLOAD["state"], "media": _media(mw.col), "output": str(output)}


T("version", "Get Anki version", lambda: {"anki": col().sched_ver(), "mcp": "1.0.0"})

T("get-profiles", "List available profiles", lambda: __import__('aqt').mw.pm.profiles(), require_col=False)


@T("get-active-profile", "Get current profile name", require_col=False)
def get_active_profile():
    from aqt import mw
    return {"profile": mw.pm.name}


@T("reload-collection", "Reload the collection")
def reload_collection():
    from aqt import mw
    mw.col.close()
    mw.loadCollection()
    return {"reloaded": True}


@T("request-permission", "Request API permission", require_col=False)
def request_permission():
    return {"permission": "granted", "requireApiKey": False, "version": 6}


@T("api-reflect", "Get API reflection info", require_col=False)
def api_reflect(scopes: list[str] = None, actions: list[str] = None):
    from .base import _registry
    all_actions = list(_registry.keys())
    if actions:
        return {"scopes": scopes or [], "actions": {a: a in all_actions for a in actions}}
    return {"scopes": scopes or [], "actions": all_actions}


@T("load-profile", "Load a different profile", require_col=False)
def load_profile(name: str):
    from aqt import mw
    if name not in mw.pm.profiles():
        raise ToolError(f"Profile not found: {name}")
    mw.pm.load(name)
    mw.loadCollection()
    return {"loaded": name}


@T("multi", "Execute multiple actions")
def multi(actions: list[dict]):
    from ..handler_registry import execute
    results = []
    for a in actions:
        action = a.get("action")
        params = a.get("params", {})
        try:
            result = execute(action, params)
            results.append(result)
        except Exception as e:
            results.append({"error": str(e)})
    return {"results": results}
