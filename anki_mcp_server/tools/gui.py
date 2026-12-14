"""GUI interaction tools."""
import os
from .base import T, ToolError, col


def gui_browse(query: str = ""):
    from aqt import mw
    from aqt.browser import Browser
    browser = mw.app.activeWindow()
    if not isinstance(browser, Browser):
        mw.onBrowse()
        browser = mw.app.activeWindow()
    if query:
        browser.form.searchEdit.lineEdit().setText(query)
        browser.onSearchActivated()
    return {"opened": True, "query": query}


def gui_add_cards(deck_name: str = None, model_name: str = None, fields: dict = None):
    from aqt import mw
    mw.onAddCard()
    add = mw.app.activeWindow()

    if deck_name:
        deck = col().decks.by_name(deck_name)
        if deck:
            add.deckChooser.deck.setText(deck_name)

    return {"opened": True}


def gui_current_card():
    from aqt import mw
    if not mw.reviewer or not mw.reviewer.card:
        return {"inReview": False}
    c = mw.reviewer.card
    return {
        "inReview": True, "cardId": c.id, "noteId": c.nid, "deckId": c.did,
        "question": c.question(), "answer": c.answer(),
    }


def gui_show_answer():
    from aqt import mw
    if mw.reviewer and mw.reviewer.card:
        mw.reviewer._showAnswer()
        return {"shown": True}
    return {"shown": False, "error": "Not in review"}


def gui_show_question():
    from aqt import mw
    if mw.reviewer and mw.reviewer.card:
        mw.reviewer._showQuestion()
        return {"shown": True}
    return {"shown": False, "error": "Not in review"}


def gui_deck_browser():
    from aqt import mw
    mw.moveToState("deckBrowser")
    return {"opened": True}


def gui_undo():
    from aqt import mw
    if col().undo_status().undo:
        mw.undo()
        return {"undone": True}
    return {"undone": False, "error": "Nothing to undo"}


def gui_edit_note(note_id: int):
    from aqt import mw
    mw.onBrowse()
    browser = mw.app.activeWindow()
    browser.form.searchEdit.lineEdit().setText(f"nid:{note_id}")
    browser.onSearchActivated()
    return {"opened": True, "noteId": note_id}


def gui_select_card(card_id: int):
    from aqt import mw
    from aqt.browser import Browser
    browser = mw.app.activeWindow()
    if isinstance(browser, Browser):
        browser.selectCards([card_id])
        return {"selected": card_id}
    return {"selected": False, "error": "Browser not open"}


def gui_selected_notes():
    from aqt import mw
    from aqt.browser import Browser
    browser = mw.app.activeWindow()
    if isinstance(browser, Browser):
        return {"notes": list(set(c.nid for c in browser.selectedCards()))}
    return {"notes": [], "error": "Browser not open"}


def gui_start_card_timer():
    from aqt import mw
    if mw.reviewer and mw.reviewer.card:
        mw.reviewer.card.startTimer()
        return {"started": True}
    return {"started": False, "error": "Not in review"}


def gui_answer_card(ease: int):
    from aqt import mw
    if not 1 <= ease <= 4:
        raise ToolError("Ease must be 1-4")
    if mw.reviewer and mw.reviewer.card:
        mw.reviewer._answerCard(ease)
        return {"answered": True, "ease": ease}
    return {"answered": False, "error": "Not in review"}


def gui_deck_overview(deck_name: str):
    from aqt import mw
    deck = col().decks.by_name(deck_name)
    if not deck:
        raise ToolError(f"Deck not found: {deck_name}")
    col().decks.select(deck["id"])
    mw.moveToState("overview")
    return {"opened": True, "deckName": deck_name}


def gui_deck_review(deck_name: str):
    from aqt import mw
    deck = col().decks.by_name(deck_name)
    if not deck:
        raise ToolError(f"Deck not found: {deck_name}")
    col().decks.select(deck["id"])
    mw.moveToState("review")
    return {"started": True, "deckName": deck_name}


def gui_import_file(path: str):
    from aqt import mw
    if not os.path.exists(path):
        raise ToolError(f"File not found: {path}")
    mw.handleImport(path)
    return {"importing": path}


def gui_exit_anki():
    from aqt import mw
    mw.close()
    return {"closing": True}


def gui_check_database():
    from aqt import mw
    result = mw.col.fix_integrity()
    return {"result": result}


def gui_play_audio(side: str = "question"):
    from aqt import mw
    if mw.reviewer and mw.reviewer.card:
        mw.reviewer.playAudio("answer" if side == "answer" else "question")
        return {"playing": True, "side": side}
    return {"playing": False, "error": "Not in review"}


def gui_check_card(card_id: int, side: str = "question", steps: list = None, width: int = 700, height: int = 900):
    """Show a card as the reviewer does, in a window of its own, and act on it. Nothing is rated or saved.

    steps: {"click": css selector, "nth": 0}, {"text": "abc"}, {"key": "D", "mods": ["ctrl", "alt", "shift", "cmd"]},
    {"side": "answer"}, {"wait": seconds}, {"shot": path}. Stand-ins for the reviewer's shortcuts (space,
    return, 1 to 4, e) report the keys a review would have taken from the card; for that, Anki must be the front app.
    """
    from aqt import gui_hooks, mw
    from PyQt6.QtTest import QTest
    from aqt.qt import QDialog, QEventLoop, QKeySequence, QShortcut, Qt, QTimer, QVBoxLayout
    from aqt.theme import theme_manager
    from aqt.webview import AnkiWebView
    import json

    def pause(seconds):
        loop = QEventLoop()
        QTimer.singleShot(int(seconds * 1000), loop.quit)
        loop.exec()

    def js(code, timeout=10):
        loop, out = QEventLoop(), []
        web.page().runJavaScript(code, lambda v: (out.append(v), loop.quit()))
        QTimer.singleShot(timeout * 1000, loop.quit)
        loop.exec()
        return out[0] if out else None

    card = col().get_card(card_id)
    window = QDialog(mw)
    window.setWindowTitle("Card check")
    window.resize(width, height)
    web = AnkiWebView(window)
    box = QVBoxLayout(window)
    box.setContentsMargins(0, 0, 0, 0)
    box.addWidget(web)
    taken, log = [], []
    for k in ["Space", "Return", "1", "2", "3", "4", "e"]:
        QShortcut(QKeySequence(k), window, activated=lambda k=k: taken.append(k))

    def show(which):
        text = card.question() if which == "question" else card.answer()
        text = mw.prepare_card_text_for_display(text)
        text = gui_hooks.card_will_show(text, card, "reviewQuestion" if which == "question" else "reviewAnswer")
        body = theme_manager.body_classes_for_card_ord(card.ord)
        js(f"_showQuestion({json.dumps(text)}, '', {json.dumps(body)}); 1" if which == "question"
           else f"_showAnswer({json.dumps(text)}, {json.dumps(body)}); 1")
        pause(1)

    def press(key, mods=(), text=""):
        flags = Qt.KeyboardModifier.NoModifier
        mac = {"ctrl": Qt.KeyboardModifier.MetaModifier, "cmd": Qt.KeyboardModifier.ControlModifier,
               "alt": Qt.KeyboardModifier.AltModifier, "shift": Qt.KeyboardModifier.ShiftModifier}
        for m in mods:
            flags |= mac[m]
        # QTest offers the key to shortcuts first, as a real key press does
        QTest.keyClick(web.focusProxy() or web, text if text and not flags else key, flags)
        pause(0.1)

    named = {"Return": ("Key_Return", "\r"), "Space": ("Key_Space", " "), "Backspace": ("Key_Backspace", "")}
    try:
        window.show()
        window.raise_()
        window.activateWindow()
        web.stdHtml(mw.reviewer.revHtml(), css=["css/reviewer.css"],
                    js=["js/mathjax.js", "js/vendor/mathjax/tex-chtml-full.js", "js/reviewer.js"], context=mw.reviewer)
        pause(1)
        show("question")
        if side == "answer":
            show("answer")
        web.setFocus()
        active = window.isActiveWindow()  # Qt offers keys to shortcuts only then
        for step in steps or []:
            if "click" in step:
                log.append(js(f"""(()=>{{const e=document.querySelectorAll({json.dumps(step["click"])})[{int(step.get("nth", 0))}];
                    if(!e) return "not found"; e.focus(); e.click(); return "clicked "+(e.textContent||e.tagName).slice(0,40)}})()"""))
            elif "text" in step:
                for c in step["text"]:
                    press(Qt.Key(ord(c.upper())), ["shift"] if c.isupper() else [], c)
            elif "key" in step:
                k, t = named.get(step["key"], (None, None))
                mods = step.get("mods", [])
                plain = not set(mods) & {"ctrl", "cmd"}
                press(getattr(Qt.Key, k) if k else Qt.Key(ord(step["key"].upper())), mods,
                      (t if k else step["key"]) if plain else "")
            elif "side" in step:
                show(step["side"])
            elif "wait" in step:
                pause(min(float(step["wait"]), 20))
            elif "shot" in step:
                log.append(web.grab().save(step["shot"]))
        page = js("document.getElementById('qa').innerText")
        return {"page": page, "steps": log, "taken_by_review": taken if active else "unknown: Anki was not the front app"}
    finally:
        web.cleanup()
        window.close()
        window.deleteLater()


# One tool, one enum. These are UI actions, not data operations - they cannot be
# dry-run or reverted, so they keep an explicit verb and stay out of the journal.
GUI_ACTIONS = {
    "browse": gui_browse,
    "add-cards": gui_add_cards,
    "current-card": gui_current_card,
    "show-answer": gui_show_answer,
    "show-question": gui_show_question,
    "deck-browser": gui_deck_browser,
    "undo": gui_undo,
    "edit-note": gui_edit_note,
    "select-card": gui_select_card,
    "selected-notes": gui_selected_notes,
    "start-card-timer": gui_start_card_timer,
    "answer-card": gui_answer_card,
    "deck-overview": gui_deck_overview,
    "deck-review": gui_deck_review,
    "import-file": gui_import_file,
    "exit-anki": gui_exit_anki,
    "check-database": gui_check_database,
    "play-audio": gui_play_audio,
    "check-card": gui_check_card,
}


@T("gui", "Drive Anki's user interface: browse, review, dialogs, undo",
   category="gui", require_col=False)
def gui(do: str, args: dict = None):
    """Dispatch a UI action. `do` names the action, `args` are its parameters.

    Nested args rather than **kwargs: the MCP schema is generated from this
    signature, and a bare **kwargs produces no usable parameter description.
    """
    action = GUI_ACTIONS.get(do)
    if action is None:
        raise ToolError(f"Unknown gui action: {do}",
                        hint=f"one of {sorted(GUI_ACTIONS)}")
    return action(**(args or {}))
