# OptGraph: incumbent analysis on CPU

Use a TensileLite development environment with rocisa and `amdclang++` available.
The compiler probes gfx942 capabilities; no GPU or client build is required.
From `projects/hipblaslt/tensilelite` in a source checkout:

```sh
HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1 python -m pytest -q tensilelite/OptGraph/tests
```

`load_logic(path)` uses `LibraryIO` to construct live gfx942 solutions.
`Oracle(solution).evaluate("GlobalSplitU", 1)` replays the control and edit on
separate copies of the incumbent. It resets both assignment flags. The verdict
contains generator legality, rejection reasons, derived changes (excluding the
requested edit), the edited signature and the trace. Failed derivations have no
completed closure. The incumbent and generator defaults are never edited.

Only an explicit `with track(state) as (tracked, trace)` uses the dict proxy;
pass `tracked` to the derivation. `enabled=False` passes the input dict through.
There is no global switch, monkey-patch or change to normal solution construction.
The proxy observes named lookups, not bulk copies or iteration. It attributes
reads since the previous write to the next write or the generator's `reject`
call and records keys looked up by `Component` and `Components` helpers. These
are observed edges, not proof of causality or a trace of unexecuted assembly
generation. Legality comes from TensileLite itself, not from those edges.

The active signature hashes consumed registered parameters plus the complete
problem and internal argument support records. It intentionally ignores library
indices and names. Matching signatures do **not** establish identical machine
code or performance. Generator legality alone never authorizes a runtime change.
