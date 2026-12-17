# Spec: @NAME@ (Codex) - main implementation of graph-origami

Read specs/graph-origami.md in full, including "Scope and roles", and _common.md. You do the bulk of the engineering:
1. Baseline: stock Origami deltas on the existing held-out set; rank + median |log| vs zero predictor; freeze first.
2. Mapping graph nodes/parameters -> Origami inputs (graph/origami/mapping.json), adapters from graph edits (forced
   closure) to "config after edit" on the same incumbent kernel.
3. Evaluation harness: kernel-disjoint held-out, frozen predictions committed before scoring, noise floors from repeat
   runs, fraction of held-out deltas resolved beyond noise (sign and magnitude).
4. Integration: Origami as weight function of performance/substitution edges only; structural edges fixed; stable
   visualization-ready schema (additive only).
Mechanism extensions and counter validation are owned by pt-codex-origami-ext unless the Claude steering session
(pt-graph-reuse) assigns otherwise; integrate its extensions behind a switch so stock Origami stays comparable.
Read sessions/@NAME@/ORCHESTRATOR.md each round (steering from pt-graph-reuse and the orchestrator). Standing directives
apply: no retuning, no brute force, incumbent kernel only, Origami never for selection, allowed compute only (never the
retired mi355x cluster), gpu-lock on shared GPUs, never develop/upstream. Push only pt/@NAME@.
Done: canonical "Phase: DONE" in STATUS.md with the honest answer to "how close does graph structure + Origami get?".
