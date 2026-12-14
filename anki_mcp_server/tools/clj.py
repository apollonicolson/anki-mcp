"""Keep the card runtimes in the media folder, where they sync like pictures.

cljs/src/study/card.cljs compiles to _clj-card.js. A template that should run
code ends with LOADER; scripts/clj-templates.py adds it. langs/*/build.sh
make the workers for other languages, which a card loads only when it shows one.
"""
import os

from .base import col

NAMES = ["_clj-card.js", "_code-worker.js", "_zig-worker.js", "_zigtool.wasm", "_zig.wasm", "_zig-lib.gz", "_zig-rt.o",
         "_elisp-worker.js", "_emacs.js", "_emacs.wasm.gz", "_emacs.pdmp.gz", "_emacs-lisp.gz"]


def install():
    """Write each runtime file to the media folder if it is missing or out of date. Returns the names written."""
    if col() is None:
        return []
    built = os.path.join(os.path.dirname(os.path.dirname(__file__)), "viewer", "js")
    written = []
    for name in NAMES:
        source, target = os.path.join(built, name), os.path.join(col().media.dir(), name)
        if not os.path.isfile(source):
            continue
        with open(source, "rb") as f:
            data = f.read()
        if os.path.isfile(target):
            with open(target, "rb") as f:
                if f.read() == data:
                    continue
            os.remove(target)  # Anki rescans media only when the folder changes, not a file in it
        with open(target, "wb") as f:
            f.write(data)
        written.append(name)
    return written


try:
    install()  # after reload-tools; at startup __init__ calls it once the profile is open
except Exception as e:
    print(f"AnkiMCP Server: card runtime not installed: {e}")
