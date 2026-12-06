# Roadmap: anki-mcp and the collection consolidation

Goal: turn the live collection (Mac profile `Apollo`, 154,162 notes, 630 decks on
2026-12-06) into a small set of formal courses built on a few well-designed note
types, using anki-mcp as the only write path.

## Standing rules (decided 2026-12-06)

- **Master collection:** Mac profile `Apollo`. Fedora's copy is checked once,
  read-only, for notes the Mac lacks.
- **Every write:** `speculate` on a copy, `diff`, then `apply`. Never write the
  live collection any other way.
- **Applied without review:** tag and field edits (journal-revert can undo them).
- **Batched for review:** deletes, note-type merges, schema changes (these force a
  full AnkiWeb upload). A batch is a speculated value plus a one-page summary in
  `~/Documents/anki/consolidation/batches/`. Nothing in it is applied until Apollo
  says yes.
- **Git:** one commit per finished phase, pushed to `apollonicolson/anki-mcp` main.
- **Course order:** the downloaded decks are topics Apollo intends to study, so
  an unreviewed deck is not a low priority. Courses are built per topic, by
  merging the decks on that topic that overlap (decided 2026-12-06).
- **Generation effect:** AI proposes, merges and audits; Apollo writes or edits
  the cards that become course material.

## Phase 0: write path (done 2026-12-06, except the last item)

- [x] `anki {cmd:"speculate", script}` runs Python on a copy
- [x] `anki {cmd:"apply"}`: refuses on drift, journals targets, checks the result
- [x] Mac snapshots (`cp -c`) and Mac interpreter lookup
- [ ] Host/Origin allowlist: verify after the next Anki restart
      (Origin `http://evil.example` must get 403, loopback 200)

Gate: the checks above pass; commit and push.

## Phase 1: fewer tools (done 2026-12-06)

- [x] 15 tools advertised (`CORE_TOOLS`); the rest are hidden behind
      `legacy_tools` (default off) and can be called via `anki {cmd:"tool"}`.
      Delete nothing before 2027-01-06, and only if unused by then.
- [x] `scripts/`: `retag`, `field-fill`, `notetype-remap`, loaded by `name`
      with `params` in speculate and apply. Dedupe stays in `anki` analyze
      until Phase 5.
- [x] Map of each hidden tool to its replacement: `TOOL-MAP.md`

Gate: every hidden tool's job has a script or `anki` command that does it,
tested by speculating on a copy.

## Phase 2: inventory (read-only, done 2026-12-06)

Output: `~/Documents/anki/consolidation/inventory.md`

- Notes only on fedora (compared by guid)
- Decks: notes, cards, reviews in the last 90 days, lapse rate
- Note-type families (`Basic+…`, hash-suffixed copies) mapped to their field and
  template shapes
- Exact and near-duplicate notes; leeches; empty and orphaned notes; unused media

Gate: the inventory exists and its counts add up to the totals. Met: cards
and note-type counts both add up; no notes are only on fedora.

Finding that changes Phase 3: 1,835 of 154,162 notes (1.2%) have ever been
reviewed, and 98% of cards are new. About 95,000 notes are reference text,
not flashcards: the IPA drill (51,570), Bible text "Logos PCE" (31,102) and
EGW text (11,948). Remapping those into QA/Cloze would be wrong.
Decided: reference corpora move to `Library::<old deck path>` with their note
types untouched, and stay out of courses. Done 2026-12-06 by script
`move-to-library`: 94,620 cards in 104 decks; the live collection matches the
speculated copy when compared by deck name.

## Phase 3: target note types

| Type | Fields |
|---|---|
| QA | Front, Back, Why, Example, Source |
| Cloze | Text, Why, Source |
| Image Occlusion | built in (Anki 23.10+) |
| Term | Term, Definition, Why, Source (reversed card only where both directions are needed) |

- Map every family from Phase 2 to a target type, field by field.
- Each remap is a schema change, so it goes into a batch for review.

Gate: the number of note types in use falls to the target set plus documented
exceptions.

Progress: batch 001 (56 Front/Back types, 14,001 notes into `QA`) is
speculated and written up in `batches/001-qa-merge.md`, waiting for a yes.

## Phase 4: card audit

- Rubric (Matuschak): focused, precise, consistent, tractable, effortful; no
  yes/no; a single unambiguous answer; a source present.
- Tags only, applied without review: `audit::ok`, `audit::split`,
  `audit::vague`, `audit::yesno`, `audit::nosource`, `audit::leech`.
- Proposed rewrites go into a batch for Apollo to edit, not applied directly.

## Phase 5: dedupe and merge

Progress 2026-12-06: semantic overlap is done (`offline/embed.py`; see
`overlap.md`). It found 1,420 notes in 615 twin groups, tagged
`dup::sem::NNNN`. Next: one review batch per course cluster that keeps the
better note of each group.


- Exact duplicates first, then near duplicates (text and embedding similarity).
- A merge keeps the card with the most review history and deletes the rest, so
  every merge goes into a batch for review.

## Phase 6: courses

- One course per topic node: every deck under it is source material. Overlap
  between them (`~/Documents/anki/consolidation/overlap.md`: word-level done,
  semantic next) decides what merges.
- Structure: a deck hierarchy for each course, plus `course::chapter::topic` tags.
- Each course gets an outline, its ordering (new-card position), and an FSRS
  preset (desired retention 0.85 to 0.88, 5 to 10 new cards a day).
- Apollo edits the AI-proposed cards before they enter a course.

### PPL course

- Jurisdictions in scope: Australia (CASA, primary), New Zealand (CAA NZ),
  United States (FAA), and possibly Germany (EASA Part-FCL). Canada is out of
  scope.
- Applicable anywhere (ICAO): aerodynamics, meteorology, navigation, aircraft
  general knowledge, human factors, right of way, light signals, wake
  turbulence, radio procedure.
- Tags (2026-12-06): `ppl::jur::general` 3,055, `ppl::jur::us` 1,065,
  `ppl::jur::ca` 155. The Canada tag first covered 357 notes; reading them by
  hand moved 201 ICAO-common notes to general and 1 to us.
- Course structure: the general cards are the core, plus one air-law track per
  country. US cards form the US track. AU, NZ and DE air law have no cards
  yet; AI drafts them from CASA, CAA NZ and EASA sources and Apollo edits.
- The 155 Canada-only notes are proposed for deletion in batch 002.

## Phase 7: daily habit

- FSRS optimised for each preset once there are enough reviews
- Review Heatmap add-on; session target of 15 minutes or less
- Check after 30 days: still studying daily, and the daily load is flat or
  falling

## Open questions

- Settled: local model2vec (`potion-base-32M`) in `~/.cache/anki-embed/.venv`;
  cutoff 0.90 set by reading samples.
