# Kintsugi design language

Kintsugi mends broken pottery with gold, so the repair shows instead of hiding. The viewers
follow the same idea. A kernel's settings are a seam of gold across a black field. A
change that holds is set as a new fragment. A change the generator refuses stays a visible
break, with its reason next to it.

This page describes that language so the next view can use it. The reference implementation is
the parameter-space viewer: [`viewer/space.css`](viewer/space.css) holds the palette and
[`viewer/space.js`](viewer/space.js) draws the marks. The kernel graph viewer
(`viewer/graph.css`) predates this language and does not yet follow it.

## Principles

1. **Readability first.** Every mark must be legible at 1× before it can look beautiful.
2. **Gold means it holds.** Gold marks only what is certified: the values a kernel binds, an
   accepted move, and the explanation of a refusal. It never decorates.
3. **A break stays visible.** A refusal is a fact about the generator, not an error in the page.
   Mark it in red and explain it in gold.
4. **Draw only what was witnessed.** No line connects two cells just because both are lit, and
   a region of a tuning config gets counts, not a path. An unwitnessed value is unknown, not
   illegal, and must look that way.
5. **One quiet ground.** Plain black, hairline rules and white text. Only data adds color.
6. **One look.** There is one dark theme and no toggle. A page that asks for light still gets
   this one.

## Palette

The custom properties in `viewer/space.css` `:root` are the source of truth. The canvas reads
them through `palette()`, so a change made there changes both the canvas and the DOM.

| Role | Token | Value | On black | Use |
| --- | --- | --- | --- | --- |
| Ground | `--bg`, `--panel` | `#000000` | | Page, panels, stage |
| Raised | `--raised` | `#111111` | | Inputs and buttons only |
| Hairline | `--line`, `--band` | `#262626` | | Panel borders; band fill |
| Rule | `--rule` | `#363636` | | Lane rules, control borders |
| Title | `--title` | `#ffffff` | 21:1 | Headings, bound values in lists |
| Text | `--ink` | `#ececec` | 17.8:1 | Body text |
| Secondary | `--secondary`, `--band-ink` | `#d6d6dd` | 14.5:1 | Labels, values in a band |
| Muted | `--muted` | `#9d9fa2` | 7.9:1 | Counts, notes, legend |
| Hollow edge | `--hollow` | `#6f6f6f` | 4.2:1 | Dashed outline of an unwitnessed cell |
| Hollow text | `--hollow-ink` | `#8c8c8c` | 6.2:1 | The value inside that outline |
| Gold | `--lit`, `--lit-ink`, `--legal` | `#f8c762` | 13.3:1 | Seam, bound value, accepted move |
| Pale gold | `--gold-pale`, `--dest-ink` | `#fde7b0` | 17.2:1 | Proposed value |
| Deep gold | `--gold-deep` | `#8a6420` | 3.9:1 | Brackets and hover edges. Ornament only, never information |
| Fragment | `--lit-bg` | `#2b2317` | | Fill of a bound cell (gold text on it: 9.8:1) |
| Shard | `--dest-bg` | `#1c160d` | | Fill of a proposed value (pale gold on it: 14.7:1) |
| Shu | `--refused` | `#e06c58` | 6.5:1 | Refusal break |
| Persimmon | `--requested`, `--normalized` | `#ee9a5f` | 9.4:1 | Requested value; normalized request |
| Bisque | `--unchecked` | `#cdb894` | 10.9:1 | Unchecked declaration |
| Violet | `--pin` | `#b9a0f2` | 9.4:1 | Pin; released companion |
| Celadon | `--model` | `#72c6b2` | 10.4:1 | Field a cost model reads |

Ratios are WCAG contrast against `#000000`. Celadon, violet and persimmon separate categories.
Use each one only where its category appears.

## Typography

- **Sans** (`--sans`, starting with Helvetica Neue) for prose and names. **Mono** (`--mono`,
  starting with ui-monospace) for values, identifiers, commands and section labels.
- Body text is 13/1.45. The title is 15 px semibold, followed by an italic subtitle in
  secondary. The inspector heading is 17 px semibold.
- Values are mono at 11–12 px, semibold when bound. Notes and counts are 10–11.5 px. At 1×,
  nothing that carries information is smaller than 10 px.
- Section labels are 11 px mono with 0.06 em tracking, set between `[ ]` in deep gold.
- Truncate with an ellipsis to the measured width, leaving a gap. Never let two labels touch.

## Marks

Every mark differs in shape as well as color, so it still reads in grayscale and for readers
who cannot tell gold from persimmon.

| Mark | Meaning | Drawn as |
| --- | --- | --- |
| **Seam** | The values one kernel binds, in field order | A gold line, 2.2 px, on a darker bed, wandering slightly so it reads as lacquer rather than a ruled line. The wander is seeded by position, so a redraw is identical. Where it only travels between rows or past a skipped column it thins to 1.1 px at 55 % opacity and runs through the channel above the values, never through one. |
| **Fragment** | A bound value | Gold text on `--lit-bg`, with a 1 px gold edge. When zoomed far out it becomes a solid gold block. |
| **Band** | How many accepted kernels bind a value | A `--band` fill with a count on the right. In a tuning config the count is of permutations, and there is never a line. |
| **Unwitnessed** | A registered value that no kernel here binds: unknown, not illegal | A dashed `--hollow` outline with the value in `--hollow-ink`, no fill |
| **Requested** | A value the file asked for that differs from the effective one | A dashed persimmon outline, labeled `asked` |
| **Unchecked** | A declaration the generator has not checked | Bisque instead of gold, dashed in both the seam and the cell, counted in no band |
| **Proposal** | The value a chosen move sets | A **shard**: a cell with two corners cut, `--dest-bg` fill, gold edge, and `→ value` in pale gold. If no cell shows the new value, the lit cell gets a 2 px gold ring and carries `→ value` itself. |
| **Destination** | Where an accepted move lands | A shard on the new value's own cell, joined to the lit cell by a 2.8 px gold seam |
| **Released** | An accepted move whose companion fields were derived again | The proposal and destination in violet, with a dashed seam. In the move list, a double violet rule. |
| **Refusal** | A request the generator refused | A red zigzag break down the left edge of the move row. The reason is plain text. Under Rules, the explanation hangs from a gold spine with a break in it. |
| **Pin** | A value the user fixed | A 2 px violet ring |

Only a move that records its changes is drawn on the surface. A request that is accepted
without a patch, such as an accepted slice cell, is listed as legal, but its recipe says
there is nothing to apply.

## Layout and density

- From top to bottom: a header bar, a provenance strip, three columns, and a one-line legend.
  The columns are the kernel list (270 px), the surface (the rest), and the inspector
  (`clamp(336px, 25vw, 410px)`). The inspector gives way before the surface does.
- Panels are separated by 1 px hairlines, not by tone.
- The surface groups fields into lanes, and each lane is a grid of 124 px columns. A cell is
  112 × 19 px. Rows are separated by 30 px and lanes by 16 px.
- A domain of 12 values or fewer shows every value. A larger column shows 8 and folds the rest
  into one cell, which a click expands.
- Below 0.55× zoom the bound values are drawn only on the canvas. Below 0.42× field names and
  values are hidden and only the structure remains. Fit never shrinks below 0.2×.

## Interaction states

| State | Treatment |
| --- | --- |
| Hover | Control borders turn deep gold. Rows take `--accent-bg` (`#221d16`). |
| Focus | A 1 px gold outline, offset 2 px (1 px on a move row). Focus is always visible. |
| Selected kernel | `--accent-bg` and a 2 px gold rule on the left: the seam enters the list. |
| Chosen move | `--accent-bg` and an inset gold ring at 22 % opacity. The surface draws its proposals. |
| Pinned | A violet ring on the cell and a violet chip in the header. |
| Dragging | The cursor changes from `grab` to `grabbing`. Nothing else moves. |

Any change of view, whether a filter, a fold, a pin or a relayout, recomputes the chosen
move against the cells it now shows. A proposal never stays at a stale position. If a pin
excludes the selected kernel, the selection and its move are cleared.

## Motion

None. State changes are immediate, and redraws are coalesced to one per animation frame.
The page holds still because the seam is deterministic. Switching kernels must stay under
50 ms at the 95th percentile, and a test enforces it.

## Accessibility

- Text must reach at least 4.5:1 against its own ground when measured on the rendered pixels
  at 1×, not just the nominal color. Non-text marks must reach at least 3:1. Tests sample the
  digits separately from the marks next to them.
- Never carry meaning by color alone. Dashes, shards, breaks, double rules and labels carry it
  too.
- Every lit cell has an `aria-label` that names the field, the value and any proposed value.
  Moves are buttons that report `aria-pressed`. Lists are listboxes navigable with the arrow
  keys, and `/` focuses search.
- The look is `color-scheme: only dark`. There is no media query for the color scheme.

## Do not

- Add a gradient, texture, grain, glow, vignette or tinted panel. The ground is plain black.
- Add a light theme, a theme toggle or a `prefers-color-scheme` branch.
- Use gold for emphasis, branding or decoration, or red for anything other than a refusal.
- Draw a line the data did not witness, or a path through a region.
- Use dashboard furniture: KPI tiles, gauges, charts or logos. Show the structure, and give a
  way to test an edit.
- Use starfields, glowing nodes or constellations.
- Animate.
- Hard-code a color in JavaScript. Read it from the palette.
