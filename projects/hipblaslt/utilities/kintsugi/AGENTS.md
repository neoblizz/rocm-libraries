# Kintsugi

These rules apply to `utilities/kintsugi/` and `tensilelite/tensilelite/Kintsugi/` under
`projects/hipblaslt/`. Paths below are relative to `utilities/kintsugi/`.

## Comments and docstrings

- Comment only on a reason, constraint, unit or source that the code leaves unclear.
- Start a docstring with one sentence a hipBLASLt engineer can follow. Add only what a caller needs.
- Explain a term such as "supported" (the `served` verdict) at first use by naming the condition it
  stands for.
- Ground every claim in code, a test or a named source. Leave out guesses and run history.
- Fix or remove stale comments when you change the code they describe.

## Names

- A name Kintsugi reports to a person must stand on its own for a GPU-kernel engineer who has not
  read the design. This covers a record key or value, a verdict reason, a tool, a flag, a line of
  output and a term in a document.
- Use hipBLASLt's, TensileLite's and BLAS's own words where one exists, such as transA/transB,
  data type, solution, kernel, logic file and GSU. Do not coin a term, and do not use a metaphor.
- In hipblaslt-bench, `verify` checks numerical results. When you describe another check, name
  what was verified, for example "freeze verified" for a successful digest check. Do not use
  "certified", "validated" or "accuracy" for a model's forecast.
- Use one name per thing, on every surface. The terms table in `docs/zero-shot/overview.md` lists
  the names.
- Write a renamed key or value under its new name and keep reading the old one. Add a rule to
  `advisor/zeroshot/names.py`, the one place that knows an earlier name.

## Code

- Reuse existing functions, flags and tables before adding new ones. Rename an internal API and
  its callers together.
- Ask the existing capability probes what a GPU supports. Never silently choose a GPU
  architecture.

## Tests

- Run the utility suite from `utilities/` with `../tensilelite` on `PYTHONPATH`, as
  `python3 -m pytest -q kintsugi/tests`.
- Run the planner suite from `tensilelite/`, as `python3 -m pytest -q tensilelite/Kintsugi/tests`.
- Report the skip count. Tests that need `rocisa`, `origami-score` or the `origami` Python package
  skip without them.
- `docs/testing.md` describes the markers and the runner for both suites.
- `tests/test_cli.py` records the options of every `hipblaslt-kintsugi` command. Change its table
  when you add or remove a command or an option.

## Writing

These rules apply to pages, comments, docstrings and messages.

- Write plain sentences, as an engineer writes for a colleague. Prefer "is", "are" and "has".
- Use ASCII only. Do not use em dashes, en dashes, arrows, curly quotes, unicode math or emoji.
- Do not use bold as a heading or as the lead-in of a list item. Use a heading, a table or a
  sentence.
- Do not end a clause with a colon and run on into a list. Write two sentences.
- Use sentence-case headings.
- Say the specific thing. Leave out filler, praise and summaries that repeat the text.

## The wiki

The documentation of both halves of Kintsugi is one wiki in `docs/`. It has three layers.

- The sources are the code, its tests and its data files. They are the source of truth.
- The pages are the hand-written files in `docs/`. Each page explains one concept, procedure,
  design decision or case study.
- The schema is this file. It says how the wiki is organized and how to keep it current.
  `CLAUDE.md` is a link to it.

`docs/index.md` is the catalog. It lists every page with a one-line summary, grouped by category.
The generated reference lists the commands, options, MCP tools, environment variables and schemas
from the code. `docs/api-reference.md` says how to build it.

### Find things

- Read `docs/index.md` first. Pick the page by its summary, then follow its links.
- For a command, an option, a tool, a variable or a schema, use `--help` or the generated
  reference. The pages do not list them.
- Check a claim that matters against the code. If the page is wrong, fix the page.

### Keep it current

- When you change behavior, update the pages that describe it in the same change. Search `docs/`
  for the names you changed.
- When you learn something a page lacks, add it to the page it belongs to. If no page fits,
  create one and add it to `docs/index.md`.
- Keep one topic per page. Split a page that grows past about 400 lines.
- Never copy a list a tool can print. That covers signatures, options, tools, environment
  variables, files and the fields of a schema. Say which command prints the list, or link the
  generated reference.
- Link, do not duplicate. State a fact on one page and link to it from the others.
- Leave out dates, run IDs, commit hashes, test counts, hostnames and personal paths.
  `git log -- docs/` is the record of changes, so the wiki has no log page.
- Write a command exactly as it works. Tests run some of the commands in the pages.

### Check a page when you touch it

- Follow every link on the page and fix the ones that do not resolve.
- Remove or correct claims the code no longer supports.
- Make sure the page is listed in `docs/index.md` and its summary still fits.
- Run the utility suite. Its tests check the links, the commands and the names in the pages.

### Page format

- Name a file in lowercase with hyphens and the extension `.md`. Use no front matter.
- Start with an H1 title and one short paragraph that says what the page covers and who needs it.
  End with a "Related pages" section that links the neighbors.
- Link pages with relative Markdown links. Link code by a path relative to the page, to the file
  and never to a line number.
- Say what the code does and why. Name the module that implements it once.
- Use the terms of the terms table in `docs/zero-shot/overview.md`.
