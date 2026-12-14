"""Keep the Clojure card runtime in the media folder, where it syncs like a picture.

cljs/src/study/card.cljs compiles to _clj-card.js. A template that should run
Clojure ends with LOADER; scripts/clj-templates.py adds it.
"""
import os

from .base import col

NAME = "_clj-card.js"


def install():
    """Write the runtime to the media folder if it is missing or out of date."""
    source = os.path.join(os.path.dirname(os.path.dirname(__file__)), "viewer", "js", NAME)
    if col() is None or not os.path.isfile(source):
        return False
    with open(source, "rb") as f:
        data = f.read()
    target = os.path.join(col().media.dir(), NAME)
    if os.path.isfile(target):
        with open(target, "rb") as f:
            if f.read() == data:
                return False
        os.remove(target)  # Anki rescans media only when the folder changes, not a file in it
    with open(target, "wb") as f:
        f.write(data)
    return True


try:
    install()  # after reload-tools; at startup __init__ calls it once the profile is open
except Exception as e:
    print(f"AnkiMCP Server: card runtime not installed: {e}")
