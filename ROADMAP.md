# Roadmap: anki-mcp and the collection consolidation

> This is the original design. What is left to do is in
> `~/Documents/anki/PLAN.md` (since 2026-12-14); progress notes below may be old.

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
- [x] Host/Origin allowlist: checked 2026-12-14 (Origin `http://evil.example`
      gets 403; loopback is let through)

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
| Sequence | Title, Reference, Position, Context, Line, Full text, Audio, Source (memorisation: next line, recite the whole passage) |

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

Design rules, from Apollo's own notes (Tana via kora `tana-harvest/`; ChatGPT
"Design Clojure Workbench" 2026-09-17; quotes in
`~/Documents/anki/consolidation/apollo-learning-design.md`):

- **Deck = course (an activity), one level deep.** "Mapping activities, not
  subjects"; "Directories are pointless."
- **Tags = address and subjects**, as many as apply: `src::<old deck path>`
  keeps every old location, `subj::…` for topics. One item "can be in every
  place."
- **Order is a separate layer.** "Stable addresses, optional orders." Overview
  and sources first, then prerequisite order (new-card position).
- **Card types progress:** recognition (multiple choice), then cloze, then free
  recall and application ("knowledge applied, becomes understanding").
- **Support fades:** Why/Example hints show on young cards, hide on mature ones.
- **Unlock:** detail cards stay suspended until their prerequisites are mature.

Principles from Ellen White, *Education* (1903), read in the Gutenberg text
(#62102); page numbers are the book's:

| Principle | Source | In the method |
|---|---|---|
| Physiology and hygiene are "the basis of all educational effort" | Ed 195 | Health is the first course and a prerequisite for the rest |
| Simple lessons first, deeper as the learner grows | Ed 196 | Overview cards first; detail unlocks later |
| Practical hygiene matters more than "many of the technicalities" | Ed 197 | Practice cards come before technical detail, which stays (Apollo wants the detail) |
| A "thorough knowledge of these laws" | Ed 197 | Depth is kept, not trimmed |
| Study the body's "adaptation of means to ends" | Ed 198 | Design → function → disease → treatment |
| Facts alone "will prove of little benefit"; knowledge must be put to use | Ed 200 | Every course ends in application cards and real practice |
| Mental and physical powers "equally taxed" | Ed 209 | Short sessions, balanced with physical work |
| "Concentration for worthy ends"; many books may be "a positive evil" | Ed 189 | Two or three courses active at a time |
| "Cramming ... destroys health" | Ed 226 | A daily cap on study time |
| Book-only education gives "superficial thinking"; "accuracy and thoroughness" | Ed 220, 222 | Depth before breadth; hands-on work where possible |
| True education values scientific knowledge | Ed 225 | Sources are real science; speculation is labelled as such |

Steps:

1. Course list: AI proposes courses from the overlap clusters; Apollo approves
   the list (the only decision in this phase).
2. Flatten: move cards into course decks and tag `src::` first. Moves and tags
   are undoable, so they apply without a batch.
3. Pilot course end to end, then repeat per course:
   a. outline: overview cards, chapters, `subj::` tags;
   b. prerequisite edges: AI drafts, Apollo edits; stored as `pre::<id>` tags;
   c. new-card order from the edges (`reposition-new`);
   d. `QA`/`Cloze` templates read a `stage::young` tag to show or hide hints;
   e. a daily script retags stages and unsuspends cards whose prerequisites
      are mature;
   f. FSRS preset: desired retention 0.85 to 0.88, 5 to 10 new cards a day.
4. Apollo edits the AI-proposed cards before they enter a course.

### Course priorities (Apollo 2026-12-06/07)

Courses and their sources: `~/Documents/anki/consolidation/subject-map.md`.

0. Anthems: done 2026-12-07, 119 cards.
1. Bible and devotion: Cross Prayer and Straight 2 the Heart, ARISE, memorising Bible and Ellen White text, Biblical Hebrew and Greek.
2. Mathematics with computer science, Clojure included.
3. Machine learning and AI.
4. Everything else.

`scripts/sequence-cards.py` builds memorisation cards from text files.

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
