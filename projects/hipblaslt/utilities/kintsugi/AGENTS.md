# Kintsugi

Applies to `utilities/kintsugi/` and `tensilelite/tensilelite/Kintsugi/` under `projects/hipblaslt/`.

## Comments and docstrings

- Comment only on a reason, constraint, unit or source that the code leaves unclear.
- Start a docstring with one sentence a hipBLASLt engineer can follow. Add only what a caller needs.
- Explain a term such as `served` at first use by naming the condition it stands for.
- Ground every claim in code, a test or a named source. Leave out guesses and run history.
- Fix or remove stale comments when you change the code they describe.

## Code

- Reuse existing functions, flags and tables before adding new ones. Rename an internal API and its callers together.
- Ask the existing capability probes what a GPU supports. Never silently choose a GPU architecture.

## Tests

- From `utilities/`, with `../tensilelite` on `PYTHONPATH`: `python3 -m pytest -q kintsugi/tests`
- From `tensilelite/`: `python3 -m pytest -q tensilelite/Kintsugi/tests`
- Report the skip count. Tests that need `rocisa` or `origami-score` skip without them.
