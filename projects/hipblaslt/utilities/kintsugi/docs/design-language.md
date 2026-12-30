# Design language

This page describes the visual language of the Kintsugi viewers, so that a new view can use the
same palette, marks and rules. It is for anyone who changes the parameter-space viewer or adds a
page.

Kintsugi is the craft of mending broken pottery with gold, so that the repair shows. The viewers
follow the same idea. A kernel's settings are a seam of gold across a black field. A change that
holds is set as a new fragment. A change the generator refuses stays a visible break, with its
reason next to it.

The reference implementation is the parameter-space viewer.
[`viewer/space.css`](../viewer/space.css) holds the palette, and
[`viewer/space.js`](../viewer/space.js) draws the marks. The graph viewer has its own style in
[`viewer/graph.css`](../viewer/graph.css) and does not follow this language.

## Principles

1. Readability comes first. Every mark must be legible at 1x zoom before it can look beautiful.
2. Gold means it holds. In the data, gold marks only facts the generator establishes. Those are
   the values a kernel binds, an accepted move and the explanation of a refusal. Outside the
   data, gold appears only in the page mark, the focus ring, and the deep-gold brackets and
   hover edges.
3. A break stays visible. A refusal is a fact about the generator, not an error in the page.
   Mark it in red and explain it in gold.
4. Draw only what was witnessed. No line connects two cells only because both are lit, and a
   region of a tuning config gets counts, not a path. An unwitnessed value is unknown, not
   illegal, and must look that way.
5. Keep one quiet ground. The ground is plain black, with hairline rules and white text. Apart
   from the exceptions named in principle 2, only data adds color.
6. Keep one look. There is one dark theme and no toggle. A page that asks for light still gets
   this one.

## Palette

The custom properties in the `:root` rule of `viewer/space.css` are the source of truth. The
canvas reads them through `palette()`, so a change made there changes both the canvas and the
DOM.

| Role | Token | Value | On black | Use |
| --- | --- | --- | --- | --- |
| Ground | `--bg`, `--panel` | `#000000` | | Page, panels, stage |
| Raised | `--raised` | `#111111` | | Inputs and buttons, and hover in the kernel and row lists |
| Hairline | `--line`, `--band` | `#262626` | | Panel borders and band fill |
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
| Fragment | `--lit-bg` | `#2b2317` | | Fill of a bound cell (gold text on it is 9.8:1) |
| Shard | `--dest-bg` | `#1c160d` | | Fill of a proposed value (pale gold on it is 14.7:1) |
| Shu | `--refused` | `#e06c58` | 6.5:1 | Refusal break |
| Persimmon | `--requested`, `--normalized` | `#ee9a5f` | 9.4:1 | Requested value and normalized request |
| Bisque | `--unchecked` | `#cdb894` | 10.9:1 | Unchecked declaration |
| Violet | `--pin` | `#b9a0f2` | 9.4:1 | Pin and released companion |
| Celadon | `--model` | `#72c6b2` | 10.4:1 | Field a cost model reads |

Ratios are WCAG contrast against `#000000`. Celadon, violet and persimmon separate categories.
Use each one only where its category appears.

## Typography

- Prose and names use the sans stack (`--sans`, starting with Helvetica Neue). Values,
  identifiers, commands and section labels use the mono stack (`--mono`, starting with
  ui-monospace).
- Body text is 13 px with a line height of 1.45. The title is 15 px semibold, followed by an
  italic subtitle in the secondary color. The inspector heading is 17 px semibold.
- Values are mono at 11 to 12 px, semibold when bound. Notes and counts are 10 to 11.5 px. At 1x
  zoom, nothing that carries information is smaller than 10 px.
- Section labels are 11 px mono with 0.06 em tracking, set between square brackets in deep gold.
- Truncate with an ellipsis to the measured width, leaving a gap. Never let two labels touch.

## Marks

Every mark differs in shape as well as color. It still reads in grayscale, and for readers who
cannot tell gold from persimmon.

| Mark | Meaning | Drawn as |
| --- | --- | --- |
| Seam | The values one kernel binds, in field order | A gold line, 2.2 px wide, on a darker bed. It wanders slightly, so it reads as lacquer and not as a ruled line. The wander is seeded by position, so a redraw is identical. Where the line only travels between rows or past a skipped column, it thins to 1.1 px at 55% opacity and runs through the channel above the values, never through a value |
| Fragment | A bound value | Gold text on `--lit-bg`, with a 1 px gold edge. When zoomed far out it becomes a solid gold block |
| Band | How many accepted kernels bind a value | A `--band` fill with a count on the right. In the region of a tuning config the count is of permutations, and no line is drawn through the region. An accepted permutation is a witness and has its own seam |
| Unwitnessed | A registered value that no kernel here binds. It is unknown, not illegal | A dashed `--hollow` outline with the value in `--hollow-ink`, and no fill |
| Requested | A value the file asked for that differs from the effective one | A dashed persimmon outline, labeled `asked` |
| Unchecked | A declaration the generator has not checked | Bisque in place of gold, dashed in both the seam and the cell, and counted in no band |
| Proposal | The value a chosen move sets | A shard, which is a cell with two corners cut, a `--dest-bg` fill and a gold edge. It shows an arrow and the new value in pale gold. If no cell shows the new value, the lit cell gets a 2 px gold ring and carries the arrow and the value itself |
| Destination | Where an accepted move lands | A shard on the new value's own cell, joined to the lit cell by a 2.8 px gold seam |
| Released | An accepted move whose companion fields were derived again | The proposal and the destination in violet, with a dashed seam. In the move list, a double violet rule |
| Refusal | A request the generator refused | A red zigzag break down the left edge of the move row. The reason is plain text. Under Rules, the explanation hangs from a gold spine with a break in it |
| Undecided | An indeterminate request, which the oracle asked but could not decide, or an unprobed one, whose value is outside its field's registered domain and was never asked | Indeterminate is a dashed bisque rule down the left edge of the move row. Unprobed is a dotted muted rule. Each is labeled with its state |
| Pin | A value the user fixed | A 2 px violet ring |

The surface draws only the proposed kernel changes of a legal move. A launch move changes no
kernel field, so it is listed but not drawn. An accepted slice cell is listed as legal, with no
drawing and no recipe. The page keeps only slice verdicts, and the slice JSON keeps each cell's
patch.

## Layout and density

- From top to bottom, the page has a header bar, a provenance strip, three columns and a legend.
  The legend wraps onto more lines when the window is too narrow for one.
- The columns are the kernel list (270 px), the surface (the rest) and the inspector
  (`clamp(336px, 25vw, 410px)`). The inspector gives way before the surface does.
- Panels are separated by 1 px hairlines, not by tone.
- The surface groups fields into lanes, and each lane is a grid of 124 px columns. A cell is 112
  by 19 px. Rows are 30 px apart and lanes are 16 px apart.
- An enumerated domain of 12 values or fewer shows every registered value, then any bound value
  outside it. Any other column shows only the values in the file, which are bound by witnesses
  or requested in a tuning config. Above 8 such values it shows the 7 most counted and folds the
  rest into one `+N more` cell. A click on the field's heading expands or folds the column.
- A band counts the accepted kernels that bind a value. In a tuning config it counts the
  region's permutations that request the value. Once a pin is set, both count only the accepted
  kernels or permutations that bind every pin.
- Below 0.55x zoom the bound values are drawn only on the canvas. Below 0.42x, field names and
  values are hidden and only the structure remains. Fit never shrinks below 0.2x.

## Interaction states

| State | Treatment |
| --- | --- |
| Hover | Control borders turn deep gold. Kernel and row list items take `--raised`. Inspector fields and move rows take `--accent-bg` (`#221d16`). Hover never adds the gold rule or ring of a selection |
| Focus | A 1 px gold outline, offset 2 px (1 px on a move row). Focus is always visible |
| Selected kernel | `--accent-bg` and a 2 px gold rule on the left, so the seam enters the list |
| Chosen move | `--accent-bg` and an inset gold ring at 22% opacity. The surface draws its proposals |
| Pinned | A violet ring on the cell and a violet chip in the header |
| Dragging | The cursor changes from `grab` to `grabbing`. Nothing else moves |

Any change of view recomputes the chosen move against the cells the view shows. A filter, a
fold, a pin and a relayout are such changes. A proposal never stays at a stale position. If a
pin excludes the selected kernel, the selection and its move are cleared.

## Motion

There is none. State changes are immediate, and redraws are coalesced to one per animation
frame. The page holds still because the seam is deterministic. Switching kernels must stay under
50 ms at the 95th percentile, and a test enforces it.

## Accessibility

### Targets

- Text must reach at least 4.5:1 against its own ground. The ratio is measured on the rendered
  pixels at 1x zoom, because the nominal color can overstate it. Non-text marks must reach at
  least 3:1.
- Never carry meaning by color alone. Dashes, shards, breaks, double rules and labels carry it
  too.
- Every value the selected kernel binds, and every value a chosen move proposes, can be read as
  text at any zoom.

### What the viewer does

- Tests sample the rendered digits of a proposed value and of an unwitnessed value at 1x zoom,
  separately from the marks next to them.
- At 0.55x zoom and above, each lit cell on screen is a DOM cell. Its `aria-label` names the
  field, the value and any value the chosen move proposes for that field.
- Below 0.55x there are no DOM cells. Fit at 1240 by 800 lands near 0.48x, for example. The
  inspector then carries the text, which is every bound value and the chosen move's changes. Far
  out, a bound cell is a solid gold block, and a proposal can cover the value beneath it.
- Moves are buttons that report `aria-pressed`. The kernel list and the exact-row list are
  listboxes that step with the up and down arrow keys. The `/` key focuses search.
- Origin marks are 10 px.
- The look is `color-scheme: only dark`. There is no media query for the color scheme.

## What not to do

- Do not add a gradient, texture, grain, glow, vignette or tint to a ground or a panel. The
  ground is plain black. The page mark and the gold spine under Rules are the only shaded
  gradients. The refusal zigzag uses hard-edged gradient stops as a pattern, not as shading.
- Do not add a light theme, a theme toggle or a `prefers-color-scheme` branch.
- Do not use gold for emphasis or decoration beyond the exceptions in principle 2, or red for
  anything other than a refusal.
- Do not draw a line the data did not witness, or a path through a region.
- Do not add KPI tiles, gauges, charts or logos. Show the structure, and give a way to test an
  edit.
- Do not use starfields, glowing nodes or constellations.
- Do not animate.
- Do not hard-code a color in JavaScript. Read it from the palette.

## Related pages

- [Parameter space](parameter-space.md) describes the viewer this language is for and what its
  terms mean.
- [Optimization graph](optimization-graph.md) describes the graph viewer, which has its own
  style.
- [Testing](testing.md) shows how to run the browser tests, which check contrast and timing and
  need Chromium.
