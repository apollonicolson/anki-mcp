"""HTTP routes of the read-only browser view (/view). Logic is in tools/view.py.

Cards from shared decks can carry scripts, and this port also drives the
collection. So a card document is sandboxed (opaque origin, no network calls):
it can neither read /view/api nor pass the Origin check of the MCP endpoint.
"""
import mimetypes
import os
from urllib.parse import urlsplit

from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route

LOOPBACK = ("127.0.0.1", "localhost", "::1")
PAGE = os.path.join(os.path.dirname(__file__), "viewer", "index.html")
API = ("overview", "notes", "note", "notetype", "samples")
FONTS = (".woff", ".woff2", ".ttf", ".otf")

CARD = """<!doctype html><html class="{night_html}"><head><meta charset="utf-8">
<base href="/view/media/">
<link rel="stylesheet" href="/view/anki/css/webview.css"><link rel="stylesheet" href="/view/anki/css/reviewer.css">
<style>.replay-button{{font-size:20px;text-decoration:none;color:inherit;opacity:.7}}</style>
<script>window.pycmd=window.bridgeCommand=function(){{}};</script>
<script src="/view/anki/js/vendor/jquery.min.js"></script>
</head><body class="card card{n} mac {night_body}"><div id="qa">{body}</div>
<script src="/view/anki/js/mathjax.js"></script>
<script>MathJax.loader.paths.mathjax="/view/anki/js/vendor/mathjax";</script>
<script src="/view/anki/js/vendor/mathjax/tex-chtml-full.js"></script>
<script>
addEventListener("click",function(e){{var a=e.target.closest("[data-sound]");if(a){{e.preventDefault();new Audio(encodeURIComponent(a.dataset.sound)).play()}}}});
addEventListener("keydown",function(e){{if(!/INPUT|TEXTAREA/.test(e.target.tagName))parent.postMessage({{key:e.key}},"*")}});
function size(){{parent.postMessage({{card:{cid},side:"{side}",height:document.getElementById("qa").getBoundingClientRect().bottom+scrollY+45}},"*")}}
MathJax.startup.promise.then(function(){{return MathJax.typesetPromise([document.getElementById("qa")])}}).then(size,size);
new ResizeObserver(size).observe(document.getElementById("qa"));
</script></body></html>"""


def _refused(request, write=False):
    if request.url.hostname not in LOOPBACK:
        return Response("loopback only", 403)
    origin = request.headers.get("origin")
    if origin is not None and (urlsplit(origin).hostname not in LOOPBACK
                               or urlsplit(origin).netloc != request.headers.get("host")):
        return Response("other origin", 403)
    if write and (origin is None or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"):
        return Response("same origin only", 403)
    return None


def _file(root, name, request):
    """A file under root, or 404. Never follows the name outside root."""
    path = os.path.realpath(os.path.join(root, name))
    if not path.startswith(os.path.realpath(root) + os.sep) or not os.path.isfile(path):
        return Response("not found", 404)
    headers = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox"}
    if path.lower().endswith(FONTS):
        headers["Access-Control-Allow-Origin"] = "null"  # fonts need CORS, and card frames have no origin
    return FileResponse(path, media_type=mimetypes.guess_type(path)[0] or "application/octet-stream", headers=headers)


def install(app, call_main_thread):
    """Add (or replace) the /view routes on a Starlette app."""

    async def call(op, args):
        return await call_main_thread("view-http", {"op": op, "args": args})

    async def page(request):
        return _refused(request) or FileResponse(PAGE, headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"})

    async def api(request):
        op = request.path_params["op"]
        if op == "open" and request.method == "POST":
            return _refused(request, write=True) or JSONResponse(
                await call("open_in_anki", {"id": request.query_params.get("id")}))
        if op not in API or request.method != "GET":
            return Response("not found", 404)
        refused = _refused(request)
        if refused:
            return refused
        result = await call(op, dict(request.query_params))
        return JSONResponse(result, 400 if "error" in result else 200, headers={"Cache-Control": "no-store"})

    async def card(request):
        refused = _refused(request)
        if refused:
            return refused
        p = request.query_params
        side = "question" if p.get("side") == "question" else "answer"
        r = await call("card", {"id": p.get("id"), "side": side, "at": p.get("at") or None})
        if "error" in r:
            return Response(r["error"], 400)
        night = p.get("night") == "1"
        here = f"{request.url.scheme}://{request.url.netloc}"
        csp = (f"sandbox allow-scripts; default-src 'none'; script-src {here} 'unsafe-inline' 'unsafe-eval'; "
               f"style-src {here} 'unsafe-inline' https:; font-src {here} data: https:; "
               f"img-src {here} data: blob: https:; media-src {here} data: https:; base-uri {here}")
        return HTMLResponse(CARD.format(body=r["body"], n=r["ord"] + 1, cid=int(p["id"]), side=side,
                                        night_html="night-mode" if night else "",
                                        night_body="nightMode night_mode" if night else ""),
                            headers={"Content-Security-Policy": csp, "Cache-Control": "no-store"})

    async def media(request):
        refused = _media_refused(request)
        if refused:
            return refused
        root = (await call("media_dir", {}))["dir"]
        return await run_in_threadpool(_file, root, request.path_params["name"], request)

    async def anki(request):
        refused = _media_refused(request)
        if refused:
            return refused
        from aqt.utils import aqt_data_path
        return await run_in_threadpool(_file, str(aqt_data_path() / "web"), request.path_params["name"], request)

    def _media_refused(request):
        # A card frame sends "Origin: null" for fonts; nothing here is readable without the CORS header.
        return None if request.url.hostname in LOOPBACK else Response("loopback only", 403)

    async def slash(request):
        return RedirectResponse("/view/")

    routes = [Route("/view", slash), Route("/view/", page), Route("/view/card", card),
              Route("/view/api/{op}", api, methods=["GET", "POST"]),
              Route("/view/media/{name:path}", media), Route("/view/anki/{name:path}", anki)]
    app.router.routes[:] = routes + [r for r in app.router.routes if not getattr(r, "path", "").startswith("/view")]
