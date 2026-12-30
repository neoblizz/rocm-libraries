# Kintsugi

Applies to `utilities/kintsugi/` and `tensilelite/tensilelite/Kintsugi/` under `projects/hipblaslt/`.

## Comments and docstrings

- Comment only on a reason, constraint, unit or source that the code leaves unclear.
- Start a docstring with one sentence a hipBLASLt engineer can follow. Add only what a caller needs.
- Explain a term such as "supported" (the `served` verdict) at first use by naming the condition it stands for.
- Ground every claim in code, a test or a named source. Leave out guesses and run history.
- Fix or remove stale comments when you change the code they describe.

## Names

- A name Kintsugi reports to a person (a record key or value, a verdict reason, a tool, a flag, a line of
  output, a term in a document) must stand on its own for a GPU-kernel engineer who has not read the design.
- Use hipBLASLt's, TensileLite's and BLAS's own words where one exists: transA/transB, data type, solution,
  kernel, logic file, GSU. Do not coin a term, and do not use a metaphor.
- In hipblaslt-bench, `verify` checks numerical results. When describing other checks, name what was verified,
  for example "freeze verified" for a successful digest check. Do not use "certified", "validated" or
  "accuracy" for a model's forecast.
- One name per thing, on every surface. The terms table at the top of `KINTSUGI_ZERO_SHOT.md` lists them.
- A renamed key or value is written new and read old: add a rule to `advisor/zeroshot/names.py`, the one
  place that knows an earlier name.

## Code

- Reuse existing functions, flags and tables before adding new ones. Rename an internal API and its callers together.
- Ask the existing capability probes what a GPU supports. Never silently choose a GPU architecture.

## Tests

- From `utilities/`, with `../tensilelite` on `PYTHONPATH`: `python3 -m pytest -q kintsugi/tests`
- From `tensilelite/`: `python3 -m pytest -q tensilelite/Kintsugi/tests`
- Report the skip count. Tests that need `rocisa` or `origami-score` skip without them.
