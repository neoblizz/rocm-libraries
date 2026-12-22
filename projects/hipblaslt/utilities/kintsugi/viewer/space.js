// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT

// The parameter space of a logic file. Lanes hold field columns, a column holds value cells,
// and a kernel is one polyline through the one cell it binds in each field. Lit state comes
// from the selected witness alone: no stroke is drawn because two cells happen to be lit.
// The canvas draws the cells nobody selected and the strokes; the DOM draws what is lit.
(() => {
  "use strict";

  const ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";
  const STATES = ["accepted", "refused", "normalized", "indeterminate", "unprobed"];
  // The last origin is not a request's: a capability fact comes from the context.
  const ORIGINS = ["stored", "file-default", "generator-default", "derived", "context"];
  const ORIGIN_MARK = ["S", "F", "G", "D", "C"];
  const ORIGIN_TEXT = ["stored in the file", "file default", "generator default", "derived", "fact of the context"];
  const CONTEXT = 4;
  const SIZES = ["launch/M", "launch/N", "launch/Batch", "launch/K"];
  const COLUMN = 124;
  const CELL_W = 112;
  const CELL_H = 19;
  const HEAD = 34;
  const FOOT = 13;
  const ROW_GAP = 30;
  const LANE_GAP = 16;
  const LANE_HEAD = 24;
  const LEFT = 26;
  const GUTTER = 22;
  const FULL = 12; // a listed domain this small shows every value
  const MOST = 8; // cells of a column before the rest fold into one
  const DOM_CAP = 600;
  const DOM_SCALE = 0.55; // below this zoom the lit cells are drawn on the canvas only
  const ITEM = 26;
  const VIEWS = [
    ["all", "Every field"],
    ["varying", "Fields that vary in this file"],
    ["input", "Inputs only"],
    ["derived", "Derived only"],
  ];
  const KERNEL_FILTERS = [
    ["all", "All kernels"],
    ["rows", "With exact rows"],
    ["norows", "Without a row"],
    ["accepted", "Accepted"],
    ["unchecked", "Unchecked declarations"],
  ];
  const FIELD_FILTERS = [
    ["all", "All bound fields"],
    ["differs", "Requested differs from effective"],
    ["stored", "Stored in the file"],
    ["nondefault", "Not the generator default"],
    ["derived", "Derived"],
  ];

  const $ = (id) => document.getElementById(id);
  const node = (tag, className, text) => {
    const made = document.createElement(tag);
    if (className) made.className = className;
    if (text !== undefined) made.textContent = text;
    return made;
  };
  const clear = (parent) => {
    while (parent.firstChild) parent.removeChild(parent.firstChild);
  };
  const options = (select, pairs) => {
    for (const [value, label] of pairs) {
      const option = node("option", "", label);
      option.value = value;
      select.appendChild(option);
    }
  };

  // Typed values ----------------------------------------------------------------------

  function show(value) {
    if (value === null) return "null";
    if (typeof value === "string") return value === "" ? '""' : value;
    if (typeof value !== "object") return String(value);
    if (Array.isArray(value)) return "[" + value.map(show).join(", ") + "]";
    if ("f" in value || "i" in value) return value.f || value.i;
    if ("v" in value) return value.v.map(show).join(".");
    if ("s" in value) return "{" + value.s.map(show).join(", ") + "}";
    if ("m" in value) {
      return "{" + value.m.map((pair) => show(pair[0]) + ": " + show(pair[1])).join(", ") + "}";
    }
    return JSON.stringify(value);
  }

  const number = (value) => (typeof value === "number" ? value : null);

  // Columns -----------------------------------------------------------------------------

  const CODE = new Int8Array(128).fill(-1);
  for (let index = 0; index < ALPHABET.length; index++) CODE[ALPHABET.charCodeAt(index)] = index - 1;

  function decodeColumn(column, slots) {
    if (typeof column === "number") return { k: column, a: null };
    if (typeof column === "string") {
      const cells = new Int16Array(slots);
      for (let slot = 0; slot < slots; slot++) cells[slot] = CODE[column.charCodeAt(slot)];
      return { k: 0, a: cells };
    }
    return { k: 0, a: Int32Array.from(column) };
  }

  const at = (column, slot) => (column.a ? column.a[slot] : column.k);

  // Delta-coded varints, decoded exactly. A number beyond the integers a double holds
  // is refused: it is never rounded or wrapped into the key of a different row.
  function unpack(text, count) {
    const binary = atob(text);
    const numbers = new Float64Array(count);
    let before = 0;
    let filled = 0;
    let index = 0;
    while (index < binary.length) {
      let code = 0;
      let scale = 1;
      let bits = 0;
      let wide = null; // a BigInt once the code has more bits than a double keeps
      for (;;) {
        if (index >= binary.length) throw new Error("the row index is truncated");
        const byte = binary.charCodeAt(index++);
        if (bits >= 49) {
          if (wide === null) wide = BigInt(code);
          wide += BigInt(byte & 127) << BigInt(bits);
        } else {
          code += (byte & 127) * scale;
          scale *= 128;
        }
        bits += 7;
        if (byte < 128) break;
      }
      if (wide === null) before += code % 2 === 0 ? code / 2 : -(code + 1) / 2;
      else before = Number(BigInt(before) + (wide % 2n === 0n ? wide / 2n : -(wide + 1n) / 2n));
      if (!Number.isSafeInteger(before)) throw new Error("the row index holds an integer this page cannot represent");
      if (filled >= count) throw new Error("the row index holds more values than rows");
      numbers[filled++] = before;
    }
    if (filled !== count) throw new Error("the row index holds fewer values than rows");
    return numbers;
  }

  async function payload() {
    const holder = $("space-data");
    if (holder.dataset.encoding === "json") return JSON.parse(holder.textContent);
    const binary = atob(holder.textContent.trim());
    const bytes = new Uint8Array(binary.length);
    for (let index = 0; index < binary.length; index++) bytes[index] = binary.charCodeAt(index);
    const reader = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate")).getReader();
    const decoder = new TextDecoder();
    let text = "";
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      text += decoder.decode(value, { stream: true });
    }
    return JSON.parse(text + decoder.decode());
  }

  // One logic file ----------------------------------------------------------------------

  function prepare(space, catalog) {
    const slots = space.slots;
    const fields = new Map();
    for (const field of catalog.fields) fields.set(field.id, field);
    for (const field of space.fields || []) fields.set(field.id, field);
    const columns = new Map();
    for (const [id, column] of Object.entries(space.columns)) {
      const effective = decodeColumn(column.e, slots);
      columns.set(id, {
        id,
        values: column.values,
        text: column.values.map(show),
        e: effective,
        r: column.r === undefined ? effective : decodeColumn(column.r, slots),
        o: decodeColumn(column.o, slots),
        d: column.d || null,
        same: new Set((column.same || []).map((pair) => pair[0] + ">" + pair[1])),
        total: null,
      });
    }
    // The capability facts of the context: one value per field, the same for every kernel.
    const facts = (space.context && space.context.target) || {};
    for (const field of catalog.fields) {
      if (field.namespace !== "target") continue;
      let value;
      if (Object.prototype.hasOwnProperty.call(facts, field.name)) value = facts[field.name];
      else if (field.assumed !== undefined) value = field.assumed; // read with a default, not probed
      else continue;
      const fixed = { k: 0, a: null };
      columns.set(field.id, { id: field.id, values: [value], text: [show(value)], e: fixed, r: fixed, o: { k: CONTEXT, a: null }, d: null, same: new Set(), total: null });
    }
    const states = decodeColumn(space.states, slots);
    const live = new Uint8Array(slots);
    const accepted = new Uint8Array(slots);
    const loose = new Uint8Array(slots); // lit, yet unchecked: a declaration, not a witness
    const census = { accepted: 0, unchecked: 0, refused: 0 };
    for (let slot = 0; slot < slots; slot++) {
      const state = STATES[at(states, slot)];
      live[slot] = state === "refused" ? 0 : 1;
      accepted[slot] = state === "accepted" ? 1 : 0;
      loose[slot] = live[slot] && !accepted[slot] ? 1 : 0;
      census[accepted[slot] ? "accepted" : live[slot] ? "unchecked" : "refused"]++;
    }
    // A band counts witnesses. What only an unchecked kernel declares is counted apart.
    for (const column of columns.values()) {
      column.total = tally(column, accepted, slots);
      column.declared = census.unchecked ? tally(column, loose, slots) : null;
    }
    const rows = space.rows;
    // ``known`` is false when the export left the row index out: how many rows a kernel
    // has is then unknown, which is not zero.
    const index = { count: rows.count, state: rows.state, cause: rows.cause || "", sizes: [], slot: null, known: !rows.omitted, width: 0, widths: null };
    if (index.known) {
      index.sizes = rows.sizes.map((text) => unpack(text, rows.count));
      index.slot = unpack(rows.slot, rows.count);
      if (typeof rows.width === "string") index.widths = unpack(rows.width, rows.count);
      else index.width = rows.width === undefined ? index.sizes.length : rows.width;
      for (let row = 0; row < rows.count; row++) {
        if (index.slot[row] < 0 || index.slot[row] >= slots) throw new Error("an exact row selects a slot the file lacks");
      }
    }
    // How many components the raw key of a row has. Rows of one file may differ.
    index.widthOf = (row) => (index.widths ? index.widths[row] : index.width);
    index.key = (row) => index.sizes.slice(0, index.widthOf(row)).map((column) => column[row]);
    const perSlot = new Int32Array(slots);
    let bySlot = null;
    if (index.slot) {
      for (let row = 0; row < rows.count; row++) perSlot[index.slot[row]]++;
    }
    const rowsOf = (slot) => {
      if (!index.slot) return [];
      if (!bySlot) {
        bySlot = Array.from({ length: slots }, () => []);
        for (let row = 0; row < rows.count; row++) bySlot[index.slot[row]].push(row);
      }
      return bySlot[slot];
    };
    return { space, catalog, fields, columns, slots, states, live, accepted, census, index, perSlot, rowsOf };
  }

  function tally(column, members, slots) {
    const counts = new Int32Array(column.values.length);
    if (!column.e.a) {
      if (column.e.k >= 0) {
        let all = 0;
        for (let slot = 0; slot < slots; slot++) all += members[slot];
        counts[column.e.k] = all;
      }
      return counts;
    }
    const cells = column.e.a;
    for (let slot = 0; slot < slots; slot++) {
      if (members[slot] && cells[slot] >= 0) counts[cells[slot]]++;
    }
    return counts;
  }

  // State -------------------------------------------------------------------------------

  const view = {
    data: null,
    files: [],
    file: null,
    slot: -1,
    row: -1,
    pins: [], // {field, value: index into the column's values, or -1 with text}
    members: null,
    counts: new Map(),
    collapsed: new Set(["context"]),
    expanded: new Set(),
    show: "all",
    plan: null,
    lit: [],
    camera: { x: 0, y: 0, k: 1 },
    kernels: [],
    focus: null,
    dropped: -1, // a kernel that was not lit because it does not satisfy every pin
    timings: [],
  };

  // Layout: grid places come from the catalog; pixels follow from them -------------------

  function cellsOf(field, column) {
    const domain = field.domain.values || null;
    const cells = [];
    const where = column ? new Int32Array(column.values.length).fill(-1) : null;
    const listed = domain && field.domain.kind === "enum" && column && column.d;
    const whole = domain && field.domain.kind === "enum" && (domain.length <= FULL || view.expanded.has(field.id));
    if (whole) {
      const held = new Map();
      if (listed) column.d.forEach((place, value) => place >= 0 && held.set(place, value));
      domain.forEach((value, place) => {
        const bound = held.has(place) ? held.get(place) : -1;
        if (bound >= 0) where[bound] = cells.length;
        cells.push({ value: bound, domain: place, text: show(value), members: null });
      });
      if (column) {
        column.values.forEach((value, bound) => {
          if (where[bound] < 0) {
            where[bound] = cells.length;
            cells.push({ value: bound, domain: -1, text: column.text[bound], members: null, outside: true });
          }
        });
      }
    } else if (column) {
      let kept = column.values.map((_, bound) => bound);
      let rest = [];
      if (kept.length > MOST) {
        const ranked = kept.slice().sort((a, b) => column.total[b] - column.total[a] || a - b);
        const chosen = new Set(ranked.slice(0, MOST - 1));
        rest = kept.filter((bound) => !chosen.has(bound));
        kept = kept.filter((bound) => chosen.has(bound));
      }
      for (const bound of kept) {
        where[bound] = cells.length;
        cells.push({ value: bound, domain: -1, text: column.text[bound], members: null });
      }
      if (rest.length) {
        for (const bound of rest) where[bound] = cells.length;
        cells.push({ value: -1, domain: -1, text: "+" + rest.length + " more", members: rest });
      }
    }
    let foot = "";
    if (domain && !whole && column) {
      // Witnessed means bound as the effective value of an accepted kernel. A value that
      // was only requested, or only declared by an unchecked kernel, is not.
      const witnessed = witnessedValues(column);
      const others = column.values.length - witnessed;
      foot = witnessed + " of " + domain.length + " witnessed" + (others ? " · " + others + " not" : "");
    }
    else if (domain && !column) foot = domain.length + " registered";
    else if (field.domain.descriptor && !domain) {
      const [low, high] = field.domain.descriptor.range;
      foot = low + " to " + high;
    }
    return { cells, where, foot };
  }

  function witnessedValues(column) {
    let witnessed = 0;
    for (const count of column.total) if (count > 0) witnessed++;
    return witnessed;
  }

  function shown(field, column) {
    if (field.namespace === "launch") return view.show === "all" || view.show === field.block;
    if (!column && !(field.domain.values && (field.namespace === "solution" || field.namespace === "mi"))) {
      return false;
    }
    if (view.show === "varying") return Boolean(column && (column.e.a || column.r.a) && column.values.length > 1);
    if (view.show === "input") return field.block === "input";
    if (view.show === "derived") return field.block === "derived";
    return true;
  }

  function layout() {
    const file = view.file;
    const catalog = file.catalog;
    const width = catalog.width;
    const byLane = new Map(catalog.lanes.map((lane) => [lane.id, []]));
    const all = Array.from(file.fields.values()).sort(
      (a, b) => a.at[0] - b.at[0] || (a.block === b.block ? 0 : a.block === "input" ? -1 : 1) || a.at[1] - b.at[1] || a.at[2] - b.at[2],
    );
    for (const field of all) {
      const column = file.columns.get(field.id) || null;
      if (shown(field, column)) byLane.get(field.lane).push({ field, column });
    }
    const lanes = [];
    const places = [];
    let y = 10;
    for (const lane of catalog.lanes) {
      const members = byLane.get(lane.id);
      if (!members.length) continue;
      const folded = view.collapsed.has(lane.id);
      const record = { id: lane.id, label: lane.label, y, count: members.length, folded, height: LANE_HEAD };
      y += LANE_HEAD;
      if (!folded) {
        for (let start = 0; start < members.length; start += width) {
          const part = members.slice(start, start + width);
          let tallest = 0;
          const row = [];
          part.forEach((member, index) => {
            const made = cellsOf(member.field, member.column);
            const height = HEAD + made.cells.length * CELL_H + (made.foot ? FOOT : 0);
            tallest = Math.max(tallest, height);
            row.push({
              field: member.field,
              column: member.column,
              cells: made.cells,
              where: made.where,
              foot: made.foot,
              x: LEFT + GUTTER + index * COLUMN,
              y,
              height,
              order: places.length + row.length,
            });
          });
          for (const place of row) {
            place.rowTop = y;
            place.rowBottom = y + tallest;
            places.push(place);
          }
          y += tallest + ROW_GAP;
        }
      }
      record.height = y - record.y;
      lanes.push(record);
      y += LANE_GAP;
    }
    const world = { width: LEFT + 2 * GUTTER + width * COLUMN, height: y };
    const byField = new Map(places.map((place) => [place.field.id, place]));
    view.plan = { lanes, places, byField, world };
  }

  // Support: the witnesses that bind every pin --------------------------------------------

  function recount() {
    const file = view.file;
    if (!view.pins.length) {
      // Without a pin the band is every accepted witness. An unchecked declaration is
      // lit when selected and counted in no band.
      view.members = file.accepted;
      view.counts = new Map();
      for (const column of file.columns.values()) view.counts.set(column.id, column.total);
      return;
    }
    const members = Uint8Array.from(file.accepted);
    for (const pin of view.pins) {
      const column = file.columns.get(pin.field);
      for (let slot = 0; slot < file.slots; slot++) {
        if (members[slot] && (!column || pin.value < 0 || at(column.e, slot) !== pin.value)) members[slot] = 0;
      }
    }
    view.members = members;
    view.counts = new Map();
    for (const column of file.columns.values()) view.counts.set(column.id, tally(column, members, file.slots));
  }

  function supportSize() {
    let size = 0;
    for (let slot = 0; slot < view.file.slots; slot++) size += view.members[slot];
    return size;
  }

  const pinned = (field, value) => view.pins.some((pin) => pin.field === field && pin.value === value);

  // Whether a kernel may be lit: with pins set, only a witness that binds every pin.
  const satisfies = (slot) => !view.pins.length || view.members[slot] === 1;

  // What one witness lights ---------------------------------------------------------------

  function light() {
    const file = view.file;
    const cells = [];
    view.lit = cells;
    if (view.slot < 0 || !file.live[view.slot] || !satisfies(view.slot)) return;
    const slot = view.slot;
    for (const place of view.plan.places) {
      const column = place.column;
      if (!column) {
        const size = SIZES.indexOf(place.field.id);
        if (size >= 0 && view.row >= 0 && file.index.state === "accepted" && file.index.widthOf(view.row) >= SIZES.length) {
          cells.push({ place, cell: 0, value: -1, text: String(file.index.sizes[size][view.row]), origin: -1, asked: -1 });
        }
        continue;
      }
      const effective = at(column.e, slot);
      if (effective < 0) continue;
      const asked = at(column.r, slot);
      const origin = at(column.o, slot);
      cells.push({
        place,
        cell: place.where[effective],
        value: effective,
        text: column.text[effective],
        origin,
        asked: asked >= 0 && asked !== effective && ORIGINS[origin] !== "derived" && !column.same.has(asked + ">" + effective) ? asked : -1,
      });
    }
  }

  // The strokes of the selected witness: consecutive cells of that one witness.
  function strokes() {
    if (view.slot < 0) return [];
    const witness = view.file.space.ids[view.slot];
    const bound = view.lit.filter((cell) => cell.value >= 0);
    const segments = [];
    for (let index = 1; index < bound.length; index++) {
      const from = bound[index - 1];
      const to = bound[index];
      segments.push({
        witness,
        slot: view.slot,
        from: { field: from.place.field.id, value: from.value, witness },
        to: { field: to.place.field.id, value: to.value, witness },
      });
    }
    return segments;
  }

  // Drawing -------------------------------------------------------------------------------

  const stage = $("stage");
  const base = $("base");
  const path = $("path");
  const litLayer = $("lit");
  let colors = {};
  let pixel = 1;
  let pool = [];
  let queued = false;

  function palette() {
    const style = getComputedStyle(document.documentElement);
    const names = ["bg", "panel", "ink", "muted", "line", "lane", "band", "band-ink", "hollow", "lit", "lit-ink", "requested", "unchecked", "pin"];
    colors = Object.fromEntries(names.map((name) => [name, style.getPropertyValue("--" + name).trim()]));
  }

  function resize() {
    pixel = window.devicePixelRatio || 1;
    for (const canvas of [base, path]) {
      canvas.width = Math.max(1, Math.round(stage.clientWidth * pixel));
      canvas.height = Math.max(1, Math.round(stage.clientHeight * pixel));
    }
  }

  function camera(context) {
    const { x, y, k } = view.camera;
    context.setTransform(pixel * k, 0, 0, pixel * k, pixel * x, pixel * y);
  }

  function window_() {
    const { x, y, k } = view.camera;
    return { left: -x / k, top: -y / k, right: (stage.clientWidth - x) / k, bottom: (stage.clientHeight - y) / k };
  }

  const fit = (text, most) => (text.length > most ? text.slice(0, most - 1) + "…" : text);

  function drawBase() {
    const context = base.getContext("2d");
    context.setTransform(1, 0, 0, 1, 0, 0);
    context.fillStyle = colors.bg;
    context.fillRect(0, 0, base.width, base.height);
    camera(context);
    const seen = window_();
    const detail = view.camera.k >= 0.42;
    const plan = view.plan;
    context.textBaseline = "middle";
    for (const lane of plan.lanes) {
      if (lane.y > seen.bottom || lane.y + lane.height < seen.top) continue;
      context.fillStyle = colors.lane;
      context.fillRect(0, lane.y, plan.world.width, LANE_HEAD - 4);
      context.fillStyle = colors.ink;
      context.font = "600 13px system-ui, sans-serif";
      const mark = lane.folded ? "▸ " : "▾ ";
      context.fillText(mark + lane.label + "  (" + lane.count + (lane.count === 1 ? " field)" : " fields)"), 8, lane.y + (LANE_HEAD - 4) / 2);
    }
    const pinning = view.pins.length > 0;
    for (const place of plan.places) {
      if (place.x > seen.right || place.x + COLUMN < seen.left || place.y > seen.bottom || place.rowBottom < seen.top) continue;
      const field = place.field;
      if (detail) {
        context.fillStyle = field.block === "derived" ? colors.muted : colors.ink;
        context.font = "600 11px system-ui, sans-serif";
        context.fillText(fit(field.name, 19), place.x, place.y + 10);
        context.fillStyle = colors.muted;
        context.font = "10px system-ui, sans-serif";
        const kind = field.namespace + (field.facets.includes("automatic") ? " · auto" : "");
        context.fillText(fit(kind + (field.label && field.label !== field.name ? " · " + field.label : ""), 22), place.x, place.y + 23);
      } else {
        context.fillStyle = colors.line;
        context.fillRect(place.x, place.y + 8, CELL_W, 14);
      }
      const counts = place.column ? view.counts.get(place.column.id) : null;
      place.cells.forEach((cell, index) => {
        const top = place.y + HEAD + index * CELL_H;
        let count = 0;
        if (counts) {
          if (cell.members) for (const bound of cell.members) count += counts[bound];
          else if (cell.value >= 0) count = counts[cell.value];
        }
        if (count > 0) {
          context.fillStyle = colors.band;
          context.fillRect(place.x, top + 1, CELL_W, CELL_H - 2);
        } else {
          context.strokeStyle = colors.hollow;
          context.lineWidth = 1;
          context.setLineDash([3, 3]);
          context.strokeRect(place.x + 0.5, top + 1.5, CELL_W - 1, CELL_H - 3);
          context.setLineDash([]);
        }
        if (!cell.members && pinned(field.id, cell.value >= 0 ? cell.value : -2 - cell.domain)) {
          context.strokeStyle = colors.pin;
          context.lineWidth = 2;
          context.strokeRect(place.x + 1, top + 2, CELL_W - 2, CELL_H - 4);
        }
        if (detail) {
          context.font = "11px ui-monospace, Menlo, Consolas, monospace";
          context.fillStyle = count > 0 ? colors["band-ink"] : colors.hollow;
          const tail = count > 0 && (pinning || view.file.slots > 1) ? String(count) : "";
          context.fillText(fit(cell.text, tail ? 15 - tail.length : 16), place.x + 4, top + CELL_H / 2);
          if (tail) {
            context.textAlign = "right";
            context.fillStyle = colors.muted;
            context.font = "10px system-ui, sans-serif";
            context.fillText(tail, place.x + CELL_W - 4, top + CELL_H / 2);
            context.textAlign = "left";
          }
        }
      });
      if (detail && place.foot) {
        context.fillStyle = colors.muted;
        context.font = "10px system-ui, sans-serif";
        context.fillText(place.foot, place.x, place.y + HEAD + place.cells.length * CELL_H + 7);
      }
    }
  }

  const cellTop = (lit) => lit.place.y + HEAD + lit.cell * CELL_H;

  function drawPath() {
    const context = path.getContext("2d");
    context.setTransform(1, 0, 0, 1, 0, 0);
    context.clearRect(0, 0, path.width, path.height);
    if (!view.lit.length) return;
    camera(context);
    const file = view.file;
    const loose = !file.accepted[view.slot];
    const color = loose ? colors.unchecked : colors.lit;
    const right = view.plan.world.width - GUTTER + 6;
    const left = LEFT + 6;
    context.strokeStyle = color;
    context.lineWidth = 2.5;
    context.lineJoin = "round";
    context.setLineDash(loose ? [7, 5] : []);
    context.beginPath();
    let before = null;
    for (const lit of view.lit) {
      const y = cellTop(lit) + CELL_H / 2;
      const x = lit.place.x;
      if (!before) {
        context.moveTo(x, y);
      } else if (before.place.rowTop === lit.place.rowTop) {
        context.lineTo(x, y);
      } else {
        // The line leaves the row on the right, comes down the page and enters on the left.
        const turn = before.place.rowBottom + ROW_GAP / 2;
        const enter = lit.place.rowTop - 6;
        context.lineTo(right, cellTop(before) + CELL_H / 2);
        context.lineTo(right, turn);
        context.lineTo(left, turn);
        context.lineTo(left, Math.max(enter, turn));
        context.lineTo(left, y);
        context.lineTo(x, y);
      }
      context.lineTo(x + CELL_W, y);
      before = lit;
    }
    context.stroke();
    context.setLineDash([]);
    context.fillStyle = color;
    for (const lit of view.lit) context.fillRect(lit.place.x, cellTop(lit) + 1, CELL_W, CELL_H - 2);
    context.strokeStyle = colors.requested;
    context.lineWidth = 2;
    context.setLineDash([4, 3]);
    for (const lit of view.lit) {
      if (lit.asked >= 0) {
        context.strokeRect(lit.place.x + 1, lit.place.y + HEAD + lit.place.where[lit.asked] * CELL_H + 2, CELL_W - 2, CELL_H - 4);
      }
    }
    context.setLineDash([]);
  }

  function cellNode(index) {
    let made = pool[index];
    if (!made) {
      made = node("div", "cell");
      made.appendChild(node("span", "text"));
      made.appendChild(node("span", "origin"));
      made.tabIndex = -1;
      litLayer.appendChild(made);
      pool[index] = made;
    }
    return made;
  }

  function drawLit() {
    const { x, y, k } = view.camera;
    litLayer.style.transform = "translate(" + x + "px," + y + "px) scale(" + k + ")";
    const seen = window_();
    let used = 0;
    if (k >= DOM_SCALE) {
      const loose = !view.file.accepted[view.slot];
      for (const lit of view.lit) {
        const top = cellTop(lit);
        if (lit.place.x > seen.right || lit.place.x + CELL_W < seen.left || top > seen.bottom || top + CELL_H < seen.top) continue;
        if (used >= DOM_CAP) break;
        const made = cellNode(used++);
        made.hidden = false;
        made.className = loose ? "cell lit unchecked" : "cell lit";
        made.dataset.field = lit.place.field.id;
        made.dataset.value = String(lit.value);
        made.style.left = lit.place.x + "px";
        made.style.top = top + 1 + "px";
        made.style.width = CELL_W + "px";
        made.style.height = CELL_H - 2 + "px";
        made.style.outline = lit.value >= 0 && pinned(lit.place.field.id, lit.value) ? "2px solid " + colors.pin : "";
        made.firstChild.textContent = lit.text;
        made.lastChild.textContent = lit.origin >= 0 ? ORIGIN_MARK[lit.origin] : "row";
        made.setAttribute("aria-label", lit.place.field.id + " = " + lit.text);
        if (lit.asked >= 0 && used < DOM_CAP) {
          const mark = cellNode(used++);
          mark.hidden = false;
          mark.className = "cell requested";
          mark.style.outline = "";
          mark.dataset.field = lit.place.field.id;
          mark.dataset.value = String(lit.asked);
          mark.style.left = lit.place.x + "px";
          mark.style.top = lit.place.y + HEAD + lit.place.where[lit.asked] * CELL_H + 1 + "px";
          mark.style.width = CELL_W + "px";
          mark.style.height = CELL_H - 2 + "px";
          mark.firstChild.textContent = lit.place.column.text[lit.asked];
          mark.lastChild.textContent = "asked";
          mark.setAttribute("aria-label", lit.place.field.id + " requested " + lit.place.column.text[lit.asked]);
        }
      }
    }
    for (let index = used; index < pool.length; index++) pool[index].hidden = true;
  }

  function draw(everything) {
    if (!view.plan) return;
    if (everything) drawBase();
    drawPath();
    drawLit();
  }

  function schedule() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      draw(true);
    });
  }

  function fitWidth() {
    const scale = Math.min(1.25, Math.max(0.2, (stage.clientWidth - 12) / view.plan.world.width));
    view.camera = { x: 6, y: 6, k: scale };
  }

  function zoom(factor, cx, cy) {
    const { x, y, k } = view.camera;
    const next = Math.min(3, Math.max(0.12, k * factor));
    view.camera = { x: cx - ((cx - x) * next) / k, y: cy - ((cy - y) * next) / k, k: next };
    schedule();
  }

  function reveal(id) {
    const place = view.plan.byField.get(id);
    if (!place) return;
    const k = Math.max(view.camera.k, 0.8);
    view.camera = { k, x: stage.clientWidth / 2 - (place.x + CELL_W / 2) * k, y: stage.clientHeight / 3 - place.y * k };
    schedule();
  }

  // Hit testing ---------------------------------------------------------------------------

  function hit(clientX, clientY) {
    const box = stage.getBoundingClientRect();
    const { x, y, k } = view.camera;
    const wx = (clientX - box.left - x) / k;
    const wy = (clientY - box.top - y) / k;
    for (const lane of view.plan.lanes) {
      if (wy >= lane.y && wy < lane.y + LANE_HEAD - 4) return { lane };
    }
    for (const place of view.plan.places) {
      if (wx < place.x || wx >= place.x + CELL_W || wy < place.y || wy >= place.y + place.height) continue;
      if (wy < place.y + HEAD) return { place };
      const index = Math.floor((wy - place.y - HEAD) / CELL_H);
      return index < place.cells.length ? { place, cell: place.cells[index] } : { place };
    }
    return null;
  }

  function describe(found) {
    if (found.lane) return found.lane.label + ": " + found.lane.count + " fields. Click to " + (found.lane.folded ? "open." : "fold.");
    const field = found.place.field;
    const lines = [field.id + (field.title ? "  (" + field.title + ")" : "")];
    if (!found.cell) {
      if (field.description) lines.push(field.description);
      lines.push("facets: " + field.facets.join(", "));
      const domain = field.domain;
      if (domain.size !== null && domain.size !== undefined) lines.push("domain: " + domain.size + " values (" + domain.kind + ")");
      else lines.push("domain: " + domain.kind + (domain.validators ? ", checked by " + domain.validators.join(", ") : domain.opaque ? ", opaque" : ""));
      if (domain.kind === "enum" && domain.values.length > FULL) lines.push("Click to " + (view.expanded.has(field.id) ? "show only witnessed values." : "show every registered value."));
      return lines.join("\n");
    }
    const cell = found.cell;
    const counts = found.place.column ? view.counts.get(found.place.column.id) : null;
    if (cell.members) {
      lines.push(cell.members.length + " more values, each bound by fewer kernels.");
      return lines.join("\n");
    }
    lines.push("value: " + cell.text);
    const count = counts && cell.value >= 0 ? counts[cell.value] : 0;
    const scope = view.pins.length ? "accepted kernels that satisfy every pin" : "accepted kernels of this file";
    if (count > 0) lines.push("bound by " + count + " of " + supportSize() + " " + scope);
    else if (view.pins.length) lines.push("none accepted among the kernels that satisfy every pin");
    else if (cell.value >= 0 && found.place.column.declared && found.place.column.declared[cell.value] > 0) {
      lines.push("declared by " + found.place.column.declared[cell.value] + " unchecked kernels and bound by no witness: unknown, not illegal");
    } else if (cell.value >= 0) lines.push("requested or refused only, bound by no witness: unknown, not illegal");
    else lines.push("registered, with no witness in this file: unknown, not illegal");
    if (cell.outside) lines.push("outside the registered domain of this architecture");
    lines.push("Click to " + (pinned(field.id, cell.value >= 0 ? cell.value : -2 - cell.domain) ? "unpin." : "pin."));
    return lines.join("\n");
  }

  // Panels --------------------------------------------------------------------------------

  function strip() {
    const file = view.file;
    const space = file.space;
    const context = space.context;
    const holder = $("strip");
    clear(holder);
    const add = (label, text) => {
      const item = node("span");
      item.appendChild(node("b", "", label));
      item.appendChild(document.createTextNode(text));
      holder.appendChild(item);
    };
    add("context", context.arch + " · ISA " + show(context.isa) + (context.cu_count ? " · " + context.cu_count + " CU" : ""));
    add("file", space.source.logic_file);
    add("library", space.source.library_type + " · " + space.source.layout + " layout");
    add("kernels", String(file.slots));
    add("rows", file.index.count + (!file.index.known ? " (not in this page)" : file.index.state === "accepted" ? "" : " (" + file.index.state + ")"));
    add("certificate", space.profile + " · scope " + space.scope);
    add("generator", context.generator.slice(0, 12));
    add("fields", file.columns.size + " bound of " + file.fields.size);
  }

  function kernelText(slot) {
    const file = view.file;
    const read = (id) => {
      const column = file.columns.get(id);
      if (!column) return null;
      const bound = at(column.e, slot);
      return bound < 0 ? null : column.text[bound];
    };
    const parts = [];
    const m = read("derived/MacroTile0");
    const n = read("derived/MacroTile1");
    if (m !== null && n !== null) parts.push(m + "x" + n);
    const depth = read("solution/DepthU");
    if (depth !== null) parts.push("DU" + depth);
    if (file.index.known) parts.push(file.perSlot[slot] + (file.perSlot[slot] === 1 ? " row" : " rows"));
    return parts.join(" · ");
  }

  function matches(query) {
    const file = view.file;
    const text = query.trim().toLowerCase();
    if (!text) return null;
    const sizes = /^(slot:|tile:|row:)?\s*(\d+(?:\s*x\s*\d+)*)$/.exec(text);
    const found = new Uint8Array(file.slots);
    if (sizes) {
      const kind = sizes[1] || "";
      const wanted = sizes[2].split("x").map((part) => Number(part.trim()));
      if ((kind === "" || kind === "slot:") && wanted.length === 1) {
        const prefix = String(wanted[0]);
        for (let slot = 0; slot < file.slots; slot++) if (String(slot).startsWith(prefix)) found[slot] = 1;
        if (kind === "slot:") return found;
      }
      if ((kind === "" || kind === "tile:") && wanted.length === 2) {
        const first = file.columns.get("derived/MacroTile0");
        const second = file.columns.get("derived/MacroTile1");
        if (first && second) {
          for (let slot = 0; slot < file.slots; slot++) {
            const a = at(first.e, slot);
            const b = at(second.e, slot);
            if (a >= 0 && b >= 0 && number(first.values[a]) === wanted[0] && number(second.values[b]) === wanted[1]) found[slot] = 1;
          }
        }
        if (kind === "tile:") return found;
      }
      if ((kind === "" || kind === "row:") && file.index.slot && wanted.length <= file.index.sizes.length) {
        for (let row = 0; row < file.index.count; row++) {
          let same = wanted.length <= file.index.widthOf(row);
          for (let place = 0; place < wanted.length && same; place++) same = file.index.sizes[place][row] === wanted[place];
          if (same) found[file.index.slot[row]] = 1;
        }
      }
      return found;
    }
    for (const id of ["record/SolutionNameMin", "record/KernelNameMin"]) {
      const column = file.columns.get(id);
      if (!column) continue;
      const hits = column.text.map((name) => name.toLowerCase().includes(text));
      for (let slot = 0; slot < file.slots; slot++) {
        const bound = at(column.e, slot);
        if (bound >= 0 && hits[bound]) found[slot] = 1;
      }
    }
    return found;
  }

  function listKernels() {
    const file = view.file;
    const found = matches($("search").value);
    const filter = $("filter").value;
    const known = file.index.known;
    const kept = [];
    for (let slot = 0; slot < file.slots; slot++) {
      if (found && !found[slot]) continue;
      if (view.pins.length && !view.members[slot]) continue;
      if ((filter === "rows" || filter === "norows") && !known) continue; // unknown is neither
      if (filter === "rows" && !file.perSlot[slot]) continue;
      if (filter === "norows" && file.perSlot[slot]) continue;
      if (filter === "accepted" && !file.accepted[slot]) continue;
      if (filter === "unchecked" && (file.accepted[slot] || !file.live[slot])) continue;
      kept.push(slot);
    }
    view.kernels = kept;
    const note = view.pins.length ? " that satisfy every pin" : "";
    const rowless = !known && (filter === "rows" || filter === "norows") ? ". The rows are not in this page" : "";
    $("kernel-count").textContent = kept.length + " of " + file.slots + " kernels" + note + rowless;
    $("kernel-items").style.height = kept.length * ITEM + "px";
    paintKernels();
  }

  function paintItems(list, items, count, make) {
    const first = Math.max(0, Math.floor(list.scrollTop / ITEM) - 4);
    const last = Math.min(count, Math.ceil((list.scrollTop + list.clientHeight) / ITEM) + 4);
    clear(items);
    for (let index = first; index < last; index++) {
      const item = make(index);
      item.style.top = index * ITEM + "px";
      items.appendChild(item);
    }
  }

  function paintKernels() {
    const file = view.file;
    paintItems($("kernel-list"), $("kernel-items"), view.kernels.length, (index) => {
      const slot = view.kernels[index];
      const item = node("div", "item");
      item.setAttribute("role", "option");
      item.setAttribute("aria-selected", String(slot === view.slot));
      item.dataset.slot = String(slot);
      item.appendChild(node("span", "slot", "slot " + slot));
      if (!file.live[slot]) item.appendChild(node("span", "badge refused", "refused"));
      else if (!file.accepted[slot]) item.appendChild(node("span", "badge unchecked", "unchecked"));
      item.appendChild(node("span", "more", kernelText(slot)));
      return item;
    });
  }

  function rowText(row) {
    return view.file.index.key(row).join(" x ");
  }

  function paintRows() {
    const file = view.file;
    const rows = view.slot >= 0 ? file.rowsOf(view.slot) : [];
    const head = $("row-head");
    if (view.slot < 0) head.textContent = "Exact rows: select a kernel";
    else if (file.space.rows.omitted) head.textContent = "Exact rows: " + file.index.cause;
    else if (file.index.state !== "accepted") head.textContent = rows.length + " rows, indeterminate: " + file.index.cause;
    else head.textContent = rows.length ? rows.length + " exact rows of slot " + view.slot + " (M x N x batch x K)" : "Slot " + view.slot + " has no exact row. It is lit like any other.";
    $("row-items").style.height = rows.length * ITEM + "px";
    paintItems($("row-list"), $("row-items"), rows.length, (index) => {
      const row = rows[index];
      const item = node("div", "item");
      item.setAttribute("role", "option");
      item.setAttribute("aria-selected", String(row === view.row));
      item.dataset.row = String(row);
      item.appendChild(node("span", "slot", "row " + row));
      item.appendChild(node("span", "more", rowText(row)));
      return item;
    });
  }

  let inspectorRows = new Map();

  function buildInspector() {
    const file = view.file;
    const list = $("field-list");
    clear(list);
    inspectorRows = new Map();
    const lanes = new Map(file.catalog.lanes.map((lane) => [lane.id, lane.label]));
    const late = (field) => (field.lane === "context" ? 1 : 0);
    const ordered = Array.from(file.columns.keys())
      .map((id) => file.fields.get(id))
      .sort((a, b) => late(a) - late(b) || a.at[0] - b.at[0] || (a.block === b.block ? 0 : a.block === "input" ? -1 : 1) || a.at[1] - b.at[1] || a.at[2] - b.at[2]);
    let lane = null;
    let head = null;
    for (const field of [...SIZES.map((id) => file.fields.get(id)).filter(Boolean), ...ordered]) {
      if (field.lane !== lane) {
        lane = field.lane;
        head = node("div", "lane-head", lanes.get(lane) || lane);
        list.appendChild(head);
      }
      const row = node("div", "field");
      row.setAttribute("role", "listitem");
      row.dataset.field = field.id;
      row.title = field.id + (field.description ? "\n" + field.description : "");
      const label = node("span", "label", field.name);
      const value = node("span", "value");
      const origin = node("span", "origin");
      const asked = node("span", "asked");
      asked.hidden = true;
      row.append(label, value, origin, asked);
      list.appendChild(row);
      inspectorRows.set(field.id, { row, value, origin, asked, head, field, shown: null });
    }
  }

  function fillInspector() {
    const file = view.file;
    const slot = view.slot;
    const filter = $("field-filter").value;
    const text = $("field-search").value.trim().toLowerCase();
    const heads = new Map();
    for (const [id, entry] of inspectorRows) {
      const column = file.columns.get(id);
      let bound = false;
      let value = "";
      let asked = "";
      let origin = -1;
      let differs = false;
      if (column && slot >= 0 && file.live[slot]) {
        const effective = at(column.e, slot);
        const requested = at(column.r, slot);
        origin = at(column.o, slot);
        bound = effective >= 0 || requested >= 0;
        value = effective >= 0 ? column.text[effective] : "(not in the derived state)";
        differs = requested >= 0 && requested !== effective && ORIGINS[origin] !== "derived" && !column.same.has(requested + ">" + effective);
        if (requested >= 0 && requested !== effective && !differs && ORIGINS[origin] !== "derived") asked = "written as " + column.text[requested];
        if (differs) {
          const automatic = entry.field.facets.includes("automatic") && column.values[requested] === -1;
          asked = "requested " + column.text[requested] + (automatic ? " (automatic), resolved by the generator" : ", overwritten by the derivation");
        }
      } else if (!column && slot >= 0) {
        const size = SIZES.indexOf(id);
        if (view.row >= 0 && file.index.state === "accepted" && file.index.widthOf(view.row) >= SIZES.length) {
          bound = true;
          value = String(file.index.sizes[size][view.row]);
        }
      } else if (column && slot < 0) {
        value = column.values.length === 1 ? column.text[0] : column.values.length + " values in this file";
      }
      const state = bound + "|" + value + "|" + asked + "|" + origin;
      if (entry.shown !== state) {
        entry.shown = state;
        entry.value.textContent = value;
        entry.origin.textContent = origin >= 0 ? ORIGINS[origin] : !column && bound ? "row" : "";
        entry.origin.hidden = origin < 0 && !(!column && bound);
        entry.asked.textContent = asked;
        entry.asked.hidden = !asked;
        entry.row.classList.toggle("unbound", !bound);
      }
      let keep = slot < 0 ? Boolean(column) : bound;
      if (keep && text) keep = id.toLowerCase().includes(text) || value.toLowerCase().includes(text);
      if (keep && filter === "differs") keep = differs;
      else if (keep && filter === "stored") keep = ORIGINS[origin] === "stored";
      else if (keep && filter === "derived") keep = ORIGINS[origin] === "derived";
      else if (keep && filter === "nondefault") {
        const standard = entry.field.default;
        const effective = column ? at(column.e, slot < 0 ? 0 : slot) : -1;
        keep = standard !== undefined && effective >= 0 && JSON.stringify(column.values[effective]) !== JSON.stringify(standard);
      }
      entry.row.hidden = !keep;
      if (keep) heads.set(entry.head, true);
      else if (!heads.has(entry.head)) heads.set(entry.head, false);
    }
    for (const [head, any] of heads) head.hidden = !any;
  }

  function witnessPanel() {
    const file = view.file;
    const holder = $("witness");
    clear(holder);
    const slot = view.slot;
    const title = node("h2");
    const facts = node("dl");
    const fact = (label, text, className) => {
      facts.appendChild(node("dt", "", label));
      facts.appendChild(node("dd", className || "", text));
    };
    if (slot < 0) {
      title.textContent = "No kernel selected";
      holder.appendChild(title);
      holder.appendChild(
        node("p", "note", "Every field shows the band of values the kernels of this file bind, with counts and no strokes. Select a kernel to light the one value it binds in every field."),
      );
      fact("kernels", String(file.slots));
      fact("support", supportSize() + (view.pins.length ? " accepted kernels satisfy every pin" : " accepted witnesses form the band"));
      if (file.census.unchecked) fact("unchecked", file.census.unchecked + " declarations, counted in no band");
      if (file.census.refused) fact("refused", String(file.census.refused));
      holder.appendChild(facts);
      return;
    }
    const state = STATES[at(file.states, slot)];
    const unchecked = (file.space.unchecked || {})[String(slot)];
    const refused = (file.space.refused || {})[String(slot)];
    title.appendChild(document.createTextNode("Slot " + slot));
    title.appendChild(node("span", "pill " + state, unchecked ? "unchecked" : state));
    holder.appendChild(title);
    if (state === "accepted") fact("certificate", "derives · " + file.space.profile + " · scope " + file.space.scope + " · checked by the generator");
    else if (unchecked) fact("certificate", "none: an unchecked declaration. " + unchecked + ".");
    else fact("certificate", "none: " + (refused || state));
    fact("witness", file.space.ids[slot], "mono");
    fact("context", file.space.context.id, "mono");
    const name = file.columns.get("record/SolutionNameMin");
    if (name && at(name.e, slot) >= 0) fact("name", name.text[at(name.e, slot)], "mono name");
    fact("bound", view.lit.filter((cell) => cell.value >= 0).length + " fields on the canvas, one value each");
    fact("rows", file.index.known ? String(file.perSlot[slot]) : "unknown: the row index is not in this page");
    if (view.row >= 0) {
      fact("row " + view.row, file.index.state === "accepted" ? rowText(view.row) + " (M x N x batch x K)" : rowText(view.row) + " · indeterminate: " + file.index.cause);
    }
    fact("moves", state === "accepted" ? "none asked in this page" : "none: an unchecked kernel has no moves");
    holder.appendChild(facts);
  }

  function pinsPanel() {
    const holder = $("pins");
    clear(holder);
    view.pins.forEach((pin, index) => {
      const button = node("button", "pin", pin.field.split("/")[1] + " = " + pin.text + "  ✕");
      button.type = "button";
      button.title = "Unpin " + pin.field;
      button.addEventListener("click", () => {
        view.pins.splice(index, 1);
        repin();
      });
      holder.appendChild(button);
    });
  }

  function status() {
    const file = view.file;
    const parts = [];
    if (view.pins.length) parts.push(supportSize() + " of " + file.slots + " kernels satisfy every pin");
    parts.push(view.slot < 0 ? "no kernel selected" : "slot " + view.slot + (view.row >= 0 ? ", row " + view.row : ""));
    if (view.dropped >= 0) parts.push("slot " + view.dropped + " does not satisfy every pin and is not lit");
    $("status").textContent = parts.join(" · ");
  }

  // Actions -------------------------------------------------------------------------------

  // Selecting a kernel reads the embedded witness table and nothing else.
  // A kernel that does not bind every pin is not selected: nothing of it may stay lit.
  function select(slot, row) {
    const started = performance.now();
    const kept = slot < 0 || satisfies(slot);
    view.dropped = kept ? -1 : slot;
    view.slot = kept ? slot : -1;
    view.row = row === undefined || !kept ? -1 : row;
    light();
    draw(false);
    fillInspector();
    witnessPanel();
    paintKernels();
    paintRows();
    status();
    void stage.offsetHeight;
    view.timings.push(performance.now() - started);
  }

  function selectRow(row) {
    const file = view.file;
    if (!file.index.slot || row < 0 || row >= file.index.count) return;
    select(file.index.slot[row], row);
  }

  // A change of pins changes the support. A selected kernel outside the new support is
  // deselected, and the lit cells and strokes are computed again from what is left.
  function repin() {
    recount();
    view.dropped = view.slot >= 0 && !satisfies(view.slot) ? view.slot : -1;
    if (view.dropped >= 0) {
      view.slot = -1;
      view.row = -1;
    }
    light();
    pinsPanel();
    listKernels();
    draw(true);
    fillInspector();
    witnessPanel();
    paintRows();
    status();
  }

  function togglePin(field, value, text) {
    const index = view.pins.findIndex((pin) => pin.field === field && pin.value === value);
    if (index >= 0) view.pins.splice(index, 1);
    else {
      const same = view.pins.findIndex((pin) => pin.field === field);
      if (same >= 0) view.pins.splice(same, 1);
      view.pins.push({ field, value, text });
    }
    repin();
  }

  function relayout() {
    layout();
    light();
    draw(true);
  }

  function open(index) {
    view.file = view.files[index];
    $("file").value = String(index);
    view.slot = -1;
    view.row = -1;
    view.pins = [];
    for (const option of $("filter").options) {
      option.disabled = !view.file.index.known && (option.value === "rows" || option.value === "norows");
      if (option.disabled && option.selected) $("filter").value = "all";
    }
    view.expanded = new Set();
    view.collapsed = new Set(["context"]);
    recount();
    layout();
    strip();
    pinsPanel();
    buildInspector();
    resize();
    fitWidth();
    listKernels();
    $("kernel-list").scrollTop = 0;
    select(-1);
    view.timings = [];
    draw(true);
  }

  function legend() {
    const holder = $("legend");
    const add = (className, text) => {
      const item = node("span");
      if (className) item.appendChild(node("i", "swatch " + className));
      item.appendChild(document.createTextNode(text));
      holder.appendChild(item);
    };
    add("lit", "lit: bound by the selected kernel, one cell per field, joined by its one line");
    add("requested", "requested value that differs from the effective one");
    add("band", "bound by accepted kernels of the file (count)");
    add("hollow", "registered, no witness here: unknown, not illegal");
    add("unchecked", "unchecked declaration (dashed line), counted in no band");
    add("pin", "pinned");
    add("", "origin: " + ORIGIN_MARK.map((mark, index) => mark + " " + ORIGIN_TEXT[index]).join(" · "));
  }

  function wire() {
    options($("view"), VIEWS);
    options($("filter"), KERNEL_FILTERS);
    options($("field-filter"), FIELD_FILTERS);
    $("file").addEventListener("change", (event) => open(Number(event.target.value)));
    $("view").addEventListener("change", (event) => {
      view.show = event.target.value;
      relayout();
    });
    $("fit").addEventListener("click", () => {
      fitWidth();
      schedule();
    });
    $("zoom-in").addEventListener("click", () => zoom(1.25, stage.clientWidth / 2, stage.clientHeight / 2));
    $("zoom-out").addEventListener("click", () => zoom(0.8, stage.clientWidth / 2, stage.clientHeight / 2));
    $("search").addEventListener("input", listKernels);
    $("filter").addEventListener("change", listKernels);
    $("field-search").addEventListener("input", fillInspector);
    $("field-filter").addEventListener("change", fillInspector);
    $("kernel-list").addEventListener("scroll", paintKernels);
    $("row-list").addEventListener("scroll", paintRows);
    $("kernel-items").addEventListener("click", (event) => {
      const item = event.target.closest(".item");
      if (item) select(Number(item.dataset.slot));
    });
    $("row-items").addEventListener("click", (event) => {
      const item = event.target.closest(".item");
      if (item) select(view.slot, Number(item.dataset.row));
    });
    $("kernel-list").addEventListener("keydown", (event) => {
      if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
      event.preventDefault();
      const here = view.kernels.indexOf(view.slot);
      const next = Math.min(view.kernels.length - 1, Math.max(0, here + (event.key === "ArrowDown" ? 1 : -1)));
      if (!view.kernels.length) return;
      const list = $("kernel-list");
      if (next * ITEM < list.scrollTop) list.scrollTop = next * ITEM;
      else if ((next + 1) * ITEM > list.scrollTop + list.clientHeight) list.scrollTop = (next + 1) * ITEM - list.clientHeight;
      select(view.kernels[next]);
    });
    $("field-list").addEventListener("click", (event) => {
      const row = event.target.closest(".field");
      if (!row) return;
      if (view.focus) view.focus.classList.remove("focus");
      view.focus = row;
      row.classList.add("focus");
      const field = view.file.fields.get(row.dataset.field);
      if (field && view.collapsed.has(field.lane)) {
        view.collapsed.delete(field.lane);
        relayout();
      }
      reveal(row.dataset.field);
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "/" && !/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) {
        event.preventDefault();
        $("search").focus();
      }
    });

    let drag = null;
    stage.addEventListener("pointerdown", (event) => {
      drag = { x: event.clientX, y: event.clientY, cx: view.camera.x, cy: view.camera.y, moved: false };
      stage.setPointerCapture(event.pointerId);
    });
    stage.addEventListener("pointermove", (event) => {
      const tip = $("tip");
      if (drag) {
        const dx = event.clientX - drag.x;
        const dy = event.clientY - drag.y;
        if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
        if (drag.moved) {
          stage.classList.add("dragging");
          tip.hidden = true;
          view.camera = { x: drag.cx + dx, y: drag.cy + dy, k: view.camera.k };
          schedule();
        }
        return;
      }
      const found = hit(event.clientX, event.clientY);
      if (!found) {
        tip.hidden = true;
        return;
      }
      const box = stage.getBoundingClientRect();
      tip.textContent = describe(found);
      tip.hidden = false;
      tip.style.left = Math.min(event.clientX - box.left + 14, box.width - 300) + "px";
      tip.style.top = Math.min(event.clientY - box.top + 16, box.height - 80) + "px";
    });
    stage.addEventListener("pointerleave", () => {
      $("tip").hidden = true;
    });
    stage.addEventListener("pointerup", (event) => {
      const moved = drag && drag.moved;
      drag = null;
      stage.classList.remove("dragging");
      if (moved) return;
      const found = hit(event.clientX, event.clientY);
      if (!found) return;
      if (found.lane) {
        if (view.collapsed.has(found.lane.id)) view.collapsed.delete(found.lane.id);
        else view.collapsed.add(found.lane.id);
        relayout();
      } else if (found.cell && !found.cell.members) {
        const cell = found.cell;
        togglePin(found.place.field.id, cell.value >= 0 ? cell.value : -2 - cell.domain, cell.text);
      } else if (found.place && !found.cell) {
        const field = found.place.field;
        if (field.domain.kind === "enum" && field.domain.values.length > FULL) {
          if (view.expanded.has(field.id)) view.expanded.delete(field.id);
          else view.expanded.add(field.id);
          relayout();
        }
      }
    });
    stage.addEventListener(
      "wheel",
      (event) => {
        event.preventDefault();
        const box = stage.getBoundingClientRect();
        if (event.ctrlKey || event.metaKey) {
          zoom(Math.exp(-event.deltaY * 0.0022), event.clientX - box.left, event.clientY - box.top);
        } else {
          view.camera = { x: view.camera.x - event.deltaX, y: view.camera.y - event.deltaY, k: view.camera.k };
          schedule();
        }
      },
      { passive: false },
    );
    // The stage changes size when the window does and when a panel around it fills.
    new ResizeObserver(() => {
      resize();
      draw(true);
      paintKernels();
      paintRows();
    }).observe(stage);
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
      palette();
      schedule();
    });
  }

  // What a script or a test can ask the page: the same content the canvas shows.
  function api() {
    const bound = () => view.lit.filter((cell) => cell.value >= 0);
    return {
      ready: true,
      files: () => view.files.map((file) => file.space.source.logic_file),
      open,
      select,
      selectRow,
      slots: () => view.file.slots,
      state: () => ({
        slot: view.slot,
        row: view.row,
        pins: view.pins.map((pin) => ({ field: pin.field, text: pin.text })),
        support: supportSize(),
        accepted: view.file.census.accepted,
        unchecked: view.file.census.unchecked,
        refused: view.file.census.refused,
        rows: view.slot < 0 || !view.file.index.known ? null : view.file.perSlot[view.slot],
        rowsKnown: view.file.index.known,
        dropped: view.dropped,
        kernels: view.kernels.length,
        scale: view.camera.k,
        lanes: view.plan.lanes.map((lane) => ({ id: lane.id, folded: lane.folded, fields: lane.count })),
      }),
      order: () => view.plan.places.filter((place) => place.column).map((place) => place.field.id),
      lit: () => bound().map((cell) => ({ field: cell.place.field.id, value: cell.place.column.values[cell.value], text: cell.text, origin: ORIGINS[cell.origin], dimmed: false })),
      launch: () => view.lit.filter((cell) => cell.value < 0).map((cell) => ({ field: cell.place.field.id, text: cell.text })),
      strokes,
      // What the canvas draws: the lit cells, the segments between them and the DOM cells.
      drawn: () => ({ lit: view.lit.length, segments: Math.max(0, view.lit.length - 1), cells: pool.filter((cell) => !cell.hidden).length }),
      foot: (field) => {
        const place = view.plan.byField.get(field);
        return place ? place.foot : null;
      },
      values: (field) => {
        const column = view.file.columns.get(field);
        return column ? { listed: column.values.length, witnessed: witnessedValues(column) } : null;
      },
      rowKey: (row) => view.file.index.key(row),
      unpack: (text, count) => Array.from(unpack(text, count)),
      pin: (field, text) => {
        const column = view.file.columns.get(field);
        const value = column ? column.text.indexOf(text) : -1;
        togglePin(field, value >= 0 ? value : -2, text);
      },
      unpin: () => {
        view.pins = [];
        repin();
      },
      search: (text) => {
        $("search").value = text;
        listKernels();
        return view.kernels.slice();
      },
      show: (name) => {
        $("view").value = name;
        view.show = name;
        relayout();
      },
      fold: (lane, folded) => {
        if (folded) view.collapsed.add(lane);
        else view.collapsed.delete(lane);
        relayout();
      },
      zoomTo: (scale) => {
        view.camera = { x: 6, y: 6, k: scale };
        draw(true);
      },
      reveal,
      timings: () => view.timings.slice(),
      calls: () => ({ planner: 0, scorer: 0, bench: 0, network: 0 }),
    };
  }

  async function start() {
    const began = performance.now();
    palette();
    legend();
    wire();
    resize();
    const data = await payload();
    view.data = data;
    view.files = data.spaces.map((space) => prepare(space, data.catalogs[space.catalog]));
    const picker = $("file");
    view.files.forEach((file, index) => {
      const option = node("option", "", file.space.source.logic_file + "  (" + file.slots + " kernels)");
      option.value = String(index);
      picker.appendChild(option);
    });
    open(0);
    if (data.select !== undefined) select(data.select);
    window.kintsugiSpace = api();
    window.kintsugiSpace.loaded = performance.now() - began;
    document.documentElement.dataset.ready = "1";
  }

  start().catch((error) => {
    $("status").textContent = "The page could not read its data: " + error.message;
    document.documentElement.dataset.ready = "error";
  });
})();
