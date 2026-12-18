# @NAME@ (relaunch): price GSU edits on automatic-split incumbents

Your Track B scope closed at `7254033d408` (DONE). This relaunch reopens the session for **one gated reader
change**. Set Phase to `AUTO-GSU` in STATUS. Everything in the original Track B spec
(`orchestration/specs/codex-p13-origami.md`) still applies: branch `pt/p13-origami`, merge-only history,
CONTRACT ownership (`shared/origami/**`), confidentiality, disk rules, CPU only.

## Why

Review-13 R255/R256: 112 of E1c's 113 timing-rule wins are incumbents with `GlobalSplitU: -1` (automatic split).
Track A (relaunched 13:02:57, `orchestration/specs/codex-p13-tensile-autogsu.md`) now resolves the runtime split
for exact keys, exactly as `ContractionSolution::calculateAutoGSU` does on the gfx942 304-CU profile. It emits the
GSU edit with `from` = the resolved split and the marker `derived_changes.AutoGSU = [-1, resolved]`, plus
`WorkspaceCheck` at the resolved split. At `04ea93860a3`, `edit_delta/score.py.in:check_derived_changes,incumbent`
refuse such edits: there is an unknown derivation, and `from` differs from the raw `-1`. They would be queued but
unpriced, so the product would have no predicted delta before measurement for almost every measured win. That
is the North Star's core requirement.

## Task

1. Accept the `AutoGSU` marker only when it is fully consistent:
   - `param == "GlobalSplitU"`;
   - the raw incumbent value is `-1`;
   - the marker is exactly `[-1, from]`, with `from` a positive integer and `to` valid;
   - `WorkspaceCheck` still changes only the requested split (`from` -> `to`).

   Any other derivation, or any inconsistency, keeps today's behavior: `unsupported`, never an error and never
   a guess.
2. Price the edit from the resolved split. The base state given to each backend must carry
   `GlobalSplitU = from`, not `-1`. Do not recompute `calculateAutoGSU`: Track A owns TensileLite semantics, and
   B checks consistency only. State this trust boundary in the README.
3. Keep stock analytical abstention (B-1) and every existing refusal. Formocast estimates stay labelled
   unvalidated.
4. **Tests** (masked CPU):
   - a consistent marker is priced;
   - each inconsistency is unsupported (raw not `-1`, marker not `[-1, from]`, marker missing with
     `from != raw`, extra derivations);
   - explicit-split outputs are byte-identical (rerun the M3 dry runs);
   - once Track A posts its candidate, the integrated CLI on the eight E2 exact inputs *without* specialization
     returns numeric Formocast scores for the GSU 2 -> 1 edits.
5. Post the merge candidate in STATUS Next. Review-13 gates it, then steering merges.

## Deadlines

- "Not feasible" with the reason by 14:30; merge candidate by 15:30; DONE with a clean history audit by 17:30.
