# Tool map

There are 15 core tools advertised (`CORE_TOOLS` in `tools/base.py`). Every
other tool can still be called through `anki {cmd:"tool", name, args}`, and
setting the config key `legacy_tools: true` advertises all of them again.

New collection work runs as a script: `anki {cmd:"speculate", script | name,
params}`, then `diff`, then `apply` with the same script and params. A script
has `col` (the collection) and `params` available, and sets `result`. Saved
scripts live in `anki_mcp_server/scripts/`.

| Hidden tool | Replacement |
|---|---|
| find-notes, raw-sql, schema, query-syntax, api-reflect | `anki` query / inspect; `as_of` with `sql` |
| replace-tags, apply-tags-file, clear-unused-tags | script `retag` (add, remove, rename) or `retag-rules` (regex by deck); `col.tags.clear_unused_tags()` |
| update-fields-file | script `field-fill` |
| merge-duplicates, notetype-audit | `anki` analyze; script `notetype-remap` |
| add-note, import-json, import-notes-file, can-add-notes | `anki` transact add; script with `col.add_note` |
| create-deck, rename-deck, delete-deck, create-filtered-deck, rebuild-filtered-deck | script (`col.decks.*`, `col.sched.rebuild_filtered_deck`) |
| create-model, find-and-replace-in-models | script (`col.models.*`); schema change, so it goes to a review batch |
| relearn-cards, reposition-new, extend-limits, insert-reviews | script (`col.sched.*`) |
| delete-empty-notes, check-media, optimize-database | script (`col.media.check()`, `col.optimize()`) |
| store-media-file, delete-media-file, retrieve-media-file, list-media-files, get-media-dir-path | script (`col.media.*`) |
| fsrs-enable, fsrs-status | `anki` tool call (`cmd:"tool"`): it reads the GUI-selected deck |
| import-csv, import-package | `gui` import-file, or `cmd:"tool"` |
| present-card, rate-card | `gui` current-card / answer-card |
| add-image-occlusion-note, get-image-occlusion-note | `cmd:"tool"` |
| get-active-profile, get-latest-review-id, version, request-permission, reload-collection, list-backups, multi, snapshot-restore (disabled) | `cmd:"tool"` |

Measured 2026-12-06 on a copy of the live collection (154,162 notes):
`retag` 23 notes, `field-fill` 1 note, `notetype-remap` Basic+ to Basic 54
notes (diff confirms fields moved and nothing added or removed),
`cmd:"tool"` reaching `version`.
