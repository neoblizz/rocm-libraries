// Copyright Advanced Micro Devices, Inc., or its affiliates.
// SPDX-License-Identifier: MIT

// Viewer for kintsugi.graph/1 documents. It reads only the JSON embedded in the page,
// lays the graph out in layers and turns a selection of edits into Kintsugi commands.
"use strict";

(() => {
  const graphs = [].concat(JSON.parse(document.getElementById("graph-data").textContent));
  const $ = id => document.getElementById(id);
  const NS = "http://www.w3.org/2000/svg";
  const COLUMNS = [
    ["Problem", 200],
    ["Incumbent kernel", 180],
    ["Launch parameter", 150],
    ["Guards and derived quantities", 220],
    ["Candidate edit", 300],
    ["Outcome", 200],
  ];
  const COLUMN = {
    problem: 0,
    solution: 1,
    parameter: 2,
    constraint: 3,
    derived: 3,
    edit: 4,
    outcome: 5,
  };
  const GAP = 90,
    ROW = 26,
    HEIGHT = 20,
    BLOCK = 12;
  const STATUS = {
    win: ["Win", "s-win", "✓"],
    loss: ["Loss", "s-loss", "✗"],
    unresolved: ["Unresolved", "s-unresolved", "?"],
    skipped: ["Skipped by runtime", "s-stopped", "⊘"],
    error: ["Error", "s-stopped", "!"],
    illegal: ["Illegal", "s-stopped", "⊘"],
    blocked: ["Blocked", "s-stopped", "⊘"],
    queued: ["Queued, not measured", "s-idle", "·"],
    not_queued: ["Not queued", "s-idle", "·"],
    preview: ["Preview only", "s-idle", "~"],
  };
  const FILTERS = [
    ["all", "All edits and rows", null],
    ["win", "Wins", ["win"]],
    ["loss", "Regressions", ["loss"]],
    ["unresolved", "Unresolved", ["unresolved"]],
    ["blocked", "Blocked or illegal", ["illegal", "blocked", "skipped", "error"]],
    ["untested", "Not measured", ["queued", "not_queued", "preview"]],
    ["measured", "Measured", ["win", "loss", "unresolved", "skipped", "error"]],
  ];
  const ORDERS = [
    ["logic", "Logic file order"],
    ["occupancy", "Grid occupancy"],
    ["delta", "Best measured change"],
    ["size", "Output size M x N"],
  ];
  const EDGES = {
    selects: ["Problem selects kernel", true],
    configures: ["Kernel configures parameter", true],
    proposes: ["Parameter proposes edit", true],
    blocked_by: ["Blocked by guard", true],
    unqueued: ["Left out of the queue", false],
    outcome: ["Edit outcome", true],
    satisfies: ["Satisfies guard", false],
    couples_to: ["Parameter couples to quantity", false],
    constrains: ["Guard constrains parameter", false],
    perturbs: ["Edit changes quantity", false],
  };
  const state = {
    selected: null,
    focus: false,
    status: "all",
    family: "all",
    order: "logic",
    query: "",
    types: new Set(Object.keys(EDGES).filter(type => EDGES[type][1])),
    tab: "structure",
    batch: new Map(),
  };
  const camera = { x: 0, y: 0, k: 1 };
  let G,
    visible,
    positions,
    scene,
    hood,
    floatingNodes = [],
    floatingEdges = [];

  // DOM helpers ---------------------------------------------------------------

  function h(tag, props, ...children) {
    const element = document.createElement(tag);
    for (const [name, value] of Object.entries(props || {})) {
      if (value == null || value === false) continue;
      if (name === "class") element.className = value;
      else if (name === "text") element.textContent = value;
      else if (name.startsWith("on")) element.addEventListener(name.slice(2), value);
      else element.setAttribute(name, value === true ? "" : value);
    }
    for (const child of children.flat()) {
      if (child != null && child !== false) element.append(child);
    }
    return element;
  }

  function svg(tag, attributes, text) {
    const element = document.createElementNS(NS, tag);
    for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
    if (text != null) element.textContent = text;
    return element;
  }

  const percent = value =>
    value == null
      ? "none"
      : (value > 0 ? "+" : "") + value.toFixed(Math.abs(value) < 10 ? 2 : 1) + "%";
  const number = value =>
    value == null
      ? "none"
      : Number.isInteger(value)
        ? value.toLocaleString("en-US")
        : Math.abs(value) >= 100
          ? value.toFixed(1)
          : value.toPrecision(3);
  const micro = value => (value == null ? "none" : number(value) + " µs");
  const bytes = value =>
    value == null
      ? "none"
      : value >= 2 ** 20
        ? number(value / 2 ** 20) + " MiB"
        : number(value) + " B";
  const show = value =>
    value == null
      ? "none"
      : typeof value === "object"
        ? JSON.stringify(value)
        : typeof value === "number"
          ? number(value)
          : String(value);
  const quote = text =>
    /^[A-Za-z0-9_@%+=:,.\/-]+$/.test(text) ? text : "'" + text.replaceAll("'", "'\"'\"'") + "'";
  const statusOf = status => STATUS[status] || [status, "s-idle", "·"];

  function badge(status) {
    const [label, style] = statusOf(status);
    return h("span", { class: "status " + style, text: label });
  }

  function link(id, text) {
    const node = G.nodes.get(id);
    return h("button", {
      type: "button",
      class: "link",
      text: text || (node ? node.label : id),
      onclick: () => select(id),
    });
  }

  function table(head, rows) {
    return h(
      "table",
      null,
      head &&
        h(
          "thead",
          null,
          h(
            "tr",
            null,
            head.map(cell => h("th", { text: cell })),
          ),
        ),
      h(
        "tbody",
        null,
        rows.filter(Boolean).map(row =>
          h(
            "tr",
            null,
            row.map((cell, index) =>
              h(
                index || head ? "td" : "th",
                typeof cell === "number"
                  ? { class: "num" }
                  : typeof cell === "string" && cell.length < 14
                    ? { class: "short" }
                    : null,
                typeof cell === "number" ? number(cell) : cell,
              ),
            ),
          ),
        ),
      ),
    );
  }

  function copyBlock(title, text) {
    const button = h("button", {
      type: "button",
      text: "Copy",
      onclick: () => {
        const done = () => {
          button.textContent = "Copied";
          setTimeout(() => {
            button.textContent = "Copy";
          }, 1200);
        };
        if (navigator.clipboard && navigator.clipboard.writeText)
          navigator.clipboard.writeText(text).then(done, fallback);
        else fallback();
        function fallback() {
          const area = h("textarea", { text });
          document.body.append(area);
          area.select();
          document.execCommand("copy");
          area.remove();
          done();
        }
      },
    });
    const preview =
      text.length > 60000 ? text.slice(0, 60000) + "\n... copy for the complete text" : text;
    return h(
      "div",
      { class: "copy" },
      h("header", null, h("span", { text: title }), button),
      h("pre", { text: preview }),
    );
  }

  // Graph index -----------------------------------------------------------------

  function index(graph) {
    const model = {
      graph,
      nodes: new Map(),
      out: new Map(),
      incoming: new Map(),
      edits: new Map(),
      editsOf: new Map(),
      commands: new Map(),
      domains: new Map(),
      constraints: new Map(),
      rowBlocked: new Set(),
    };
    for (const node of graph.nodes) {
      model.nodes.set(node.id, node);
      model.out.set(node.id, []);
      model.incoming.set(node.id, []);
    }
    for (const edge of graph.edges) {
      model.out.get(edge.source).push(edge);
      model.incoming.get(edge.target).push(edge);
      if (edge.type === "blocked_by" && edge.rows)
        edge.rows.forEach(row => model.rowBlocked.add("problem:" + row));
    }
    for (const edit of graph.edits) {
      model.edits.set(edit.node, edit);
      for (const owner of [edit.problem, edit.solution, edit.parameter]) {
        if (!model.editsOf.has(owner)) model.editsOf.set(owner, []);
        model.editsOf.get(owner).push(edit);
      }
    }
    for (const command of graph.runnable_commands) model.commands.set(command.id, command);
    for (const domain of graph.parameter_domains) model.domains.set(domain.name, domain);
    for (const constraint of graph.constraints) model.constraints.set(constraint.id, constraint);
    for (const node of graph.nodes) {
      const edit = model.edits.get(node.id);
      const words = [
        node.id,
        node.label,
        node.type,
        node.status,
        node.name,
        node.solution_id,
        node.solution_name,
        node.kernel_name,
        node.description,
      ];
      if (node.type === "problem")
        words.push(`${node.m}x${node.n}x${node.k}`, `m${node.m} n${node.n} k${node.k}`);
      if (edit) words.push(edit.id, edit.selector, edit.param, edit.direction);
      node.text = words.filter(Boolean).join(" ").toLowerCase();
    }
    return model;
  }

  const rowsOf = node => (node.rows ? new Set(node.rows) : null);

  function restrict(rows, other) {
    if (!rows) return other;
    if (!other) return rows;
    const both = new Set([...rows].filter(row => other.has(row)));
    return both.size ? both : false;
  }

  // Ancestors and descendants of a node, never crossing to another exact row: a kernel
  // shared by several rows connects them in the graph, but an edit of one row is not
  // upstream of its siblings.
  function neighborhood(start) {
    const nodes = new Set([start]),
      edges = new Set();
    // A guard or quantity is tied to every parameter it applies to; its own neighborhood
    // is the narrower set of edits it stopped or that change it, when there are any.
    const narrow = { constraint: "blocked_by", derived: "perturbs" }[G.nodes.get(start).type];
    const first =
      narrow && G.incoming.get(start).some(edge => edge.type === narrow) ? narrow : null;
    for (const forward of [false, true]) {
      const seen = new Set();
      const queue = [[start, rowsOf(G.nodes.get(start))]];
      while (queue.length) {
        const [id, rows] = queue.pop();
        for (const edge of (forward ? G.out : G.incoming).get(id)) {
          if (id === start && first && edge.type !== first) continue;
          const next = forward ? edge.target : edge.source;
          let allowed = restrict(rows, rowsOf(G.nodes.get(next)));
          if (allowed !== false && edge.rows) allowed = restrict(allowed, new Set(edge.rows));
          if (allowed === false) continue;
          edges.add(edge);
          const key = next + "|" + (allowed ? [...allowed].sort().join(",") : "*");
          if (seen.has(key)) continue;
          seen.add(key);
          nodes.add(next);
          queue.push([next, allowed]);
        }
      }
    }
    return { nodes, edges };
  }

  // Visibility and layout ---------------------------------------------------------

  function matches(id) {
    return !state.query || G.nodes.get(id).text.includes(state.query);
  }

  function passes(edit) {
    const statuses = FILTERS.find(filter => filter[0] === state.status)[2];
    if (statuses && !statuses.includes(edit.status)) return false;
    if (state.family !== "all" && edit.param !== state.family) return false;
    return [edit.node, edit.problem, edit.solution, edit.parameter].some(matches);
  }

  function computeVisible() {
    const shown = new Set();
    for (const edit of G.graph.edits) {
      if (!passes(edit)) continue;
      [edit.node, edit.problem, edit.solution, edit.parameter, "outcome:" + edit.status].forEach(
        id => shown.add(id),
      );
    }
    for (const node of G.graph.nodes) {
      if (node.type === "problem" && !shown.has(node.id)) {
        const wanted =
          state.status === "all" || (state.status === "blocked" && G.rowBlocked.has(node.id));
        if (wanted && (matches(node.id) || matches(node.solution))) {
          shown.add(node.id);
          shown.add(node.solution);
        }
      }
    }
    for (const node of G.graph.nodes) {
      if (node.type === "parameter" && shown.has(node.solution)) {
        const used = (G.editsOf.get(node.id) || []).some(edit => shown.has(edit.node));
        const stopped = G.out.get(node.id).some(edge => edge.type === "blocked_by");
        const family = state.family === "all" || node.name === state.family;
        if (used || (family && (state.status === "all" || (state.status === "blocked" && stopped))))
          shown.add(node.id);
      }
      if (node.type === "constraint" || node.type === "derived") shown.add(node.id);
    }
    hood = state.selected ? neighborhood(state.selected) : null;
    if (state.focus && hood) {
      for (const id of [...shown]) if (!hood.nodes.has(id)) shown.delete(id);
      shown.add(state.selected);
    }
    return shown;
  }

  function orderKey(solution) {
    const rows = solution.rows.map(row => G.nodes.get("problem:" + row)).filter(Boolean);
    if (state.order === "occupancy") {
      const values = rows
        .map(row => row.launch && row.launch.grid_occupancy)
        .filter(value => value != null);
      return values.length ? Math.min(...values) : Infinity;
    }
    if (state.order === "size") return Math.min(...rows.map(row => row.m * row.n));
    if (state.order === "delta") {
      const values = (G.editsOf.get(solution.id) || [])
        .map(edit => edit.measurement && edit.measurement.delta_pct)
        .filter(value => value != null);
      return values.length ? Math.min(...values) : Infinity;
    }
    return solution.solution_index;
  }

  function layout() {
    positions = new Map();
    const left = [];
    let cursor = 0;
    for (const [, width] of COLUMNS) {
      left.push(cursor);
      cursor += width + GAP;
    }
    const place = (id, y) => {
      const column = COLUMN[G.nodes.get(id).type];
      positions.set(id, { x: left[column], y, w: COLUMNS[column][1], column });
    };
    const solutions = G.graph.nodes.filter(
      node => node.type === "solution" && visible.has(node.id),
    );
    solutions.sort(
      (first, second) =>
        orderKey(first) - orderKey(second) || first.solution_index - second.solution_index,
    );
    let y = 0;
    for (const solution of solutions) {
      const problems = solution.rows.map(row => "problem:" + row).filter(id => visible.has(id));
      const parameters = G.out
        .get(solution.id)
        .filter(edge => edge.type === "configures" && visible.has(edge.target));
      let slots = 0;
      for (const { target } of parameters) {
        const edits = (G.editsOf.get(target) || []).filter(edit => visible.has(edit.node));
        edits.sort((first, second) => first.exact_index - second.exact_index);
        edits.forEach((edit, offset) => place(edit.node, y + (slots + offset) * ROW));
        const count = Math.max(1, edits.length);
        place(target, y + (slots + (count - 1) / 2) * ROW);
        slots += count;
      }
      const rows = Math.max(slots, problems.length, 1);
      problems.forEach((id, offset) =>
        place(id, y + ((rows - problems.length) / 2 + offset) * ROW),
      );
      place(solution.id, y + ((rows - 1) / 2) * ROW);
      y += rows * ROW + BLOCK;
    }
    const groups = [
      G.graph.nodes.filter(node => COLUMN[node.type] === 3 && visible.has(node.id)),
      G.graph.nodes.filter(node => node.type === "outcome" && visible.has(node.id)),
    ];
    const height = Math.max(y - BLOCK, ...groups.map(group => group.length * ROW), ROW);
    groups.forEach(group => group.forEach(node => place(node.id, 0)));
    for (const id of [...visible]) if (!positions.has(id)) visible.delete(id);
    scene = { width: cursor - GAP, height, left, groups };
  }

  // The few guards, quantities and outcomes connect to edits all over a tall graph, so
  // they ride along with the viewport instead of sitting where nobody is looking.
  function drift() {
    const center = ($("canvas").clientHeight / 2 - camera.y) / camera.k;
    for (const group of scene.groups) {
      const span = group.length * ROW;
      const top = Math.max(0, Math.min(center - span / 2, scene.height - span));
      group.forEach((node, offset) => {
        positions.get(node.id).y = top + offset * ROW;
      });
    }
  }

  function placeFloating() {
    drift();
    for (const [element, id] of floatingNodes) element.setAttribute("transform", transformOf(id));
    for (const [element, edge] of floatingEdges) element.setAttribute("d", wire(edge));
  }

  const transformOf = id => {
    const spot = positions.get(id);
    return `translate(${spot.x} ${spot.y + HEIGHT / 2})`;
  };

  function wire(edge) {
    const from = positions.get(edge.source),
      to = positions.get(edge.target);
    const forward = from.column <= to.column;
    const x1 = forward ? from.x + from.w : from.x,
      x2 = forward ? to.x : to.x + to.w;
    const y1 = from.y + HEIGHT / 2,
      y2 = to.y + HEIGHT / 2;
    const bend = Math.max(30, Math.abs(x2 - x1) * 0.45) * (forward ? 1 : -1);
    return `M${x1} ${y1}C${x1 + bend} ${y1} ${x2 - bend} ${y2} ${x2} ${y2}`;
  }

  // Drawing -----------------------------------------------------------------------

  function clip(text, width) {
    const limit = Math.max(4, Math.floor(width / 6.7));
    return text.length > limit ? text.slice(0, limit - 1) + "…" : text;
  }

  function annotate(node) {
    const edit = G.edits.get(node.id);
    if (edit) {
      const shape = G.nodes.get(edit.problem);
      const label = `${edit.label} ${edit.from}→${edit.to}  ${shape.m}x${shape.n}x${shape.k}`;
      if (edit.measurement && edit.measurement.delta_pct != null)
        return [label, percent(edit.measurement.delta_pct)];
      const forecast = edit.prediction.expected_delta_pct;
      return [
        label,
        forecast == null
          ? statusOf(edit.status)[0].split(",")[0].toLowerCase()
          : "≈" + percent(forecast),
      ];
    }
    if (node.type === "problem") {
      const occupancy = node.launch && node.launch.grid_occupancy;
      return [node.label, occupancy == null ? "" : number(occupancy) + "/CU"];
    }
    if (node.type === "solution")
      return [node.label, node.rows.length + (node.rows.length === 1 ? " row" : " rows")];
    if (node.type === "parameter") return [node.label, node.supported === false ? "fixed" : ""];
    if (node.type === "constraint") {
      const failed = G.constraints.get(node.id).failed;
      return [node.label, failed ? "✗ " + failed : ""];
    }
    if (node.type === "outcome") {
      const count = G.graph.edits.filter(
        edit => edit.status === node.status && visible.has(edit.node),
      ).length;
      return [node.label, String(count)];
    }
    return [node.label, ""];
  }

  function nodeClass(node) {
    const classes = ["node", "t-" + node.type];
    if (node.status) classes.push(statusOf(node.status)[1]);
    if (node.id === state.selected) classes.push("selected");
    if (hood && !hood.nodes.has(node.id)) classes.push("dim");
    const edit = G.edits.get(node.id);
    if (edit && state.batch.has(edit.selector)) classes.push("picked");
    return classes.join(" ");
  }

  function drawNode(node) {
    const spot = positions.get(node.id);
    const [label, aside] = annotate(node);
    const status = node.status ? statusOf(node.status) : null;
    const group = svg("g", {
      class: nodeClass(node),
      transform: transformOf(node.id),
      "data-id": node.id,
      role: "button",
      tabindex: -1,
      "aria-label": `${node.type}: ${label}${aside ? ", " + aside : ""}`,
    });
    group.append(
      svg("rect", { class: "body", y: -HEIGHT / 2, width: spot.w, height: HEIGHT, rx: 3 }),
    );
    group.append(svg("rect", { class: "stripe", y: -HEIGHT / 2, width: 4, height: HEIGHT, rx: 1 }));
    let indent = 10;
    if (status) {
      group.append(svg("text", { class: "glyph", x: 13, y: 4 }, status[2]));
      indent = 22;
    }
    const room = spot.w - indent - 8 - aside.length * 6.7 - (aside ? 8 : 0);
    group.append(svg("text", { x: indent, y: 4 }, clip(label, room)));
    if (aside) group.append(svg("text", { class: "aside", x: spot.w - 6, y: 4 }, aside));
    const tip = [node.id, label, aside].filter(Boolean).join("\n");
    group.append(svg("title", {}, tip));
    return group;
  }

  function drawEdges() {
    const drifting = new Set(scene.groups.flat().map(node => node.id));
    const plain = [],
      bright = [];
    floatingEdges = [];
    for (const edge of G.graph.edges) {
      if (!visible.has(edge.source) || !visible.has(edge.target)) continue;
      const lit = hood && hood.edges.has(edge);
      const kind = edge.type === "blocked_by" && edge.stage === "queue" ? "unqueued" : edge.type;
      if (!lit && !state.focus && !state.types.has(kind)) continue;
      const classes = ["edge", "e-" + edge.type];
      if (edge.type === "outcome") classes.push(statusOf(edge.status)[1]);
      if (lit) classes.push("lit");
      else if (hood) classes.push("dim");
      const path = svg("path", { class: classes.join(" "), d: wire(edge) });
      path.append(
        svg("title", {}, [edge.type.replace("_", " "), edge.reason].filter(Boolean).join(": ")),
      );
      (lit ? bright : plain).push(path);
      if (drifting.has(edge.source) || drifting.has(edge.target)) floatingEdges.push([path, edge]);
    }
    $("edges").replaceChildren(...plain, ...bright);
  }

  // A new selection changes emphasis, not layout: restyle the nodes in place so that a
  // second click still lands on the same element.
  function restyle() {
    hood = state.selected ? neighborhood(state.selected) : null;
    drawEdges();
    for (const element of $("nodes").children)
      element.setAttribute("class", nodeClass(G.nodes.get(element.dataset.id)));
  }

  function draw() {
    const drifting = new Set(scene.groups.flat().map(node => node.id));
    drift();
    $("headers").replaceChildren(
      ...COLUMNS.map(([title], column) => {
        const count = [...visible].filter(id => positions.get(id).column === column).length;
        return svg(
          "text",
          { class: "header", x: scene.left[column], y: -16 },
          `${title} (${count})`,
        );
      }),
    );
    drawEdges();
    floatingNodes = [];
    $("nodes").replaceChildren(
      ...[...visible].map(id => {
        const element = drawNode(G.nodes.get(id));
        if (drifting.has(id)) floatingNodes.push([element, id]);
        return element;
      }),
    );
    const statuses = {};
    let shown = 0;
    for (const edit of G.graph.edits) {
      if (!visible.has(edit.node)) continue;
      shown += 1;
      statuses[edit.status] = (statuses[edit.status] || 0) + 1;
    }
    const parts = Object.keys(STATUS)
      .filter(key => statuses[key])
      .map(key => `${statuses[key]} ${statusOf(key)[0].toLowerCase()}`);
    $("counts").textContent =
      `${shown} of ${G.graph.edits.length} edits` + (parts.length ? ": " + parts.join(", ") : "");
  }

  function applyCamera() {
    $("scene").setAttribute("transform", `translate(${camera.x} ${camera.y}) scale(${camera.k})`);
    placeFloating();
  }

  function fit(whole) {
    const canvas = $("canvas");
    const width = canvas.clientWidth - 32,
      height = canvas.clientHeight - 56;
    const across = width / scene.width;
    camera.k = Math.max(
      0.03,
      Math.min(1.5, whole ? Math.min(across, height / scene.height) : Math.max(across, 0.55)),
    );
    camera.x = Math.max(16, (canvas.clientWidth - scene.width * camera.k) / 2);
    camera.y = whole ? Math.max(40, (canvas.clientHeight - scene.height * camera.k) / 2 + 12) : 40;
    applyCamera();
  }

  function zoom(factor, x, y) {
    const canvas = $("canvas");
    const px = x == null ? canvas.clientWidth / 2 : x,
      py = y == null ? canvas.clientHeight / 2 : y;
    const k = Math.max(0.03, Math.min(4, camera.k * factor));
    camera.x = px + ((camera.x - px) * k) / camera.k;
    camera.y = py + ((camera.y - py) * k) / camera.k;
    camera.k = k;
    applyCamera();
  }

  function reveal(id) {
    const spot = positions.get(id);
    if (!spot) return;
    const canvas = $("canvas");
    const x = spot.x * camera.k + camera.x,
      y = spot.y * camera.k + camera.y;
    if (x < 0 || x + spot.w * camera.k > canvas.clientWidth)
      camera.x = canvas.clientWidth / 2 - (spot.x + spot.w / 2) * camera.k;
    if (y < 30 || y > canvas.clientHeight - 30)
      camera.y = canvas.clientHeight / 2 - spot.y * camera.k;
    applyCamera();
  }

  function render(refit) {
    visible = computeVisible();
    layout();
    draw();
    if (refit) fit(scene.height * 0.55 <= $("canvas").clientHeight - 56);
    else applyCamera();
  }

  function select(id, focus) {
    const focused = state.focus;
    state.selected = id && G.nodes.has(id) ? id : null;
    if (focus != null) state.focus = focus && Boolean(state.selected);
    if (!state.selected) state.focus = false;
    $("focus").setAttribute("aria-pressed", String(state.focus));
    $("focus").disabled = !state.selected;
    if (state.selected) showTab("inspect");
    if (state.selected && !state.focus && !visible.has(state.selected)) {
      // A link can point at a node the current filters hide: show everything again.
      Object.assign(state, { status: "all", family: "all", query: "" });
      $("status").value = $("family").value = "all";
      $("search").value = "";
      render(true);
    } else if (state.focus || focused) render(true);
    else restyle();
    if (state.selected) reveal(state.selected);
    renderInspector();
  }

  // Commands ------------------------------------------------------------------------

  const defaultTarget = (domain, from) =>
    from === domain.neutral ? domain.alternative : domain.neutral;

  function direction(domain, from, to) {
    if (domain.directional && to === domain.neutral) return "removal";
    if (domain.directional && from === domain.neutral) return "addition";
    return "change";
  }

  // One command can retarget a parameter to a single value, so edits that need
  // different targets for the same parameter go to separate commands.
  function compose(items) {
    const template = G.graph.command_template;
    const choices = new Map();
    for (const item of items) {
      const domain = G.domains.get(item.param);
      const choice = item.to === defaultTarget(domain, item.from) ? "" : String(item.to);
      if (!choices.has(item.param)) choices.set(item.param, new Map());
      const groups = choices.get(item.param);
      if (!groups.has(choice)) groups.set(choice, []);
      groups.get(choice).push(item);
    }
    const names = [...choices.keys()].sort();
    const count = Math.max(0, ...names.map(name => choices.get(name).size));
    const commands = [];
    for (let position = 0; position < count; position++) {
      const targets = [],
        chosen = [];
      for (const name of names) {
        const entry = [...choices.get(name)][position];
        if (!entry) continue;
        if (entry[0]) targets.push("--target", `${name}=${entry[0]}`);
        chosen.push(...entry[1]);
      }
      chosen.sort(
        (first, second) => first.row - second.row || first.param.localeCompare(second.param),
      );
      const stem =
        chosen.length === 1 ? `edit-${chosen[0].row}-${chosen[0].param}` : `batch-${position + 1}`;
      const base = [
        "run",
        ...template.plan,
        ...targets,
        ...chosen.flatMap(item => [template.edit_option, `${item.row}:${item.param}`]),
      ];
      const shell = parts =>
        template.shell_prefix + [...template.program, ...parts].map(quote).join(" ");
      commands.push({
        edits: chosen.map(item => `${item.row}:${item.param}`),
        preview: shell([
          ...base,
          ...template.preview,
          "--output",
          stem + ".preview.json",
          "--html",
          stem + ".html",
        ]),
        measure: shell([
          ...base,
          ...template.measure,
          "--output",
          stem + ".json",
          "--html",
          stem + ".html",
        ]),
      });
    }
    return commands;
  }

  function itemOf(edit, to) {
    return {
      row: edit.exact_index,
      param: edit.param,
      from: edit.from,
      to: to == null ? edit.to : to,
      edit,
    };
  }

  function editSpec(items) {
    const source = G.graph.source;
    return {
      graph_schema: G.graph.schema,
      kind: "edit_spec",
      arch: source.arch,
      logic_file: source.logic_file,
      logic_sha256: source.logic_sha256,
      edits: items.map(item => {
        const domain = G.domains.get(item.param);
        const shape = G.nodes.get("problem:" + item.row);
        const planned = item.edit && item.edit.to === item.to;
        return {
          selector: `${item.row}:${item.param}`,
          exact_index: item.row,
          problem: { m: shape.m, n: shape.n, k: shape.k, batch: shape.batch },
          solution_index: G.nodes.get(shape.solution).solution_index,
          solution_id: G.nodes.get(shape.solution).solution_id,
          parameter: item.param,
          from: item.from,
          to: item.to,
          direction: direction(domain, item.from, item.to),
          planned_edit_id: planned ? item.edit.id : null,
          status: planned ? item.edit.status : "unplanned",
          bench_override: [domain.bench_option, String(item.to)],
          tuning_overlay: { [domain.cache_column]: item.to },
        };
      }),
    };
  }

  function context(ids, items) {
    const nodes = new Set(),
      edges = new Set();
    for (const id of ids) {
      const part = neighborhood(id);
      part.nodes.forEach(node => nodes.add(node));
      part.edges.forEach(edge => edges.add(edge));
    }
    const strip = ({ text, ...node }) => node;
    return {
      graph_schema: G.graph.schema,
      kind: "subgraph",
      focus: ids,
      source: G.graph.source,
      nodes: G.graph.nodes.filter(node => nodes.has(node.id)).map(strip),
      edges: G.graph.edges.filter(edge => edges.has(edge)),
      edits: G.graph.edits.filter(edit => nodes.has(edit.node)),
      parameter_domains: G.graph.parameter_domains,
      commands: items && items.length ? compose(items) : [],
    };
  }

  function commandBlocks(items) {
    const blocks = [];
    compose(items).forEach((command, position, all) => {
      const suffix = all.length > 1 ? ` (${position + 1} of ${all.length})` : "";
      blocks.push(copyBlock("Preview on the CPU: plan, predict, no GPU" + suffix, command.preview));
      blocks.push(copyBlock("Measure on an idle GPU" + suffix, command.measure));
    });
    return blocks;
  }

  // Inspector -------------------------------------------------------------------------

  function targetControl(domain, value, apply, label) {
    const input = h("input", {
      type: "number",
      min: domain.minimum,
      max: domain.maximum,
      step: 1,
      value,
      "aria-label": "Target value",
    });
    const read = () => {
      const target = Number(input.value);
      return Number.isInteger(target) && target >= domain.minimum && target <= domain.maximum
        ? target
        : null;
    };
    const run = h("button", {
      type: "button",
      text: label,
      onclick: () => {
        if (read() != null) apply(read());
      },
    });
    input.addEventListener("input", () => {
      run.disabled = read() == null;
    });
    return h(
      "div",
      { class: "row" },
      h("span", { class: "muted", text: `${domain.label} target` }),
      input,
      domain.values.slice(0, 8).map(option =>
        h("button", {
          type: "button",
          text: String(option),
          title: `Set ${option}`,
          onclick: () => {
            input.value = option;
            input.dispatchEvent(new Event("input"));
          },
        }),
      ),
      run,
    );
  }

  function editList(edits) {
    if (!edits.length) return h("p", { class: "muted", text: "No edits." });
    return table(
      ["Edit", "Status", "Forecast", "Measured"],
      edits.map(edit => [
        link(
          edit.node,
          `${edit.label} ${edit.from}→${edit.to} @ ${G.nodes.get(edit.problem).label}`,
        ),
        badge(edit.status),
        percent(edit.prediction.expected_delta_pct),
        percent(edit.measurement && edit.measurement.delta_pct),
      ]),
    );
  }

  function traceList(trace) {
    const marks = { pass: "✓", fail: "✗", not_evaluated: "–" };
    return h(
      "ol",
      { class: "trace" },
      trace.map(entry => {
        const guard = G.nodes.get(entry.constraint);
        const facts = [];
        const format = value =>
          entry.unit === "bytes" ? bytes(value) : show(value) + (entry.unit || "");
        if (entry.observed != null) facts.push(`observed ${format(entry.observed)}`);
        if (entry.limit != null) facts.push(`limit ${format(entry.limit)}`);
        if (entry.predicted) facts.push("computed from the plan, not observed");
        return h(
          "li",
          { class: entry.status },
          h("span", {
            class: "mark",
            text: marks[entry.status],
            title: entry.status.replace("_", " "),
          }),
          h(
            "span",
            null,
            link(entry.constraint, guard.label),
            h("span", { class: "muted", text: ` · ${entry.stage}` }),
            entry.reason && h("small", { text: entry.reason }),
            facts.length ? h("small", { text: facts.join(", ") }) : null,
          ),
        );
      }),
    );
  }

  function inspectEdit(edit) {
    const domain = G.domains.get(edit.param);
    const out = [];
    const shape = G.nodes.get(edit.problem);
    out.push(
      h("p", { class: "kind", text: "Candidate edit" }),
      h("h2", { text: `${edit.param} ${edit.from} → ${edit.to}` }),
      h(
        "p",
        null,
        badge(edit.status),
        h("span", { class: "muted", text: ` · ${edit.direction} · --edit ${edit.selector}` }),
      ),
    );
    out.push(h("h3", { text: "Parameter change and what it moves" }));
    out.push(
      table(
        ["Quantity", "Before", "After"],
        [
          [link(edit.parameter, edit.param), edit.from, edit.to],
          ...edit.derived_changes.map(change => {
            const format = change.quantity.endsWith("workspace") ? bytes : show;
            return [link(change.quantity), format(change.before), format(change.after)];
          }),
        ],
      ),
    );
    out.push(
      table(null, [
        ["Problem", link(edit.problem, `row ${edit.exact_index}: ${shape.label}`)],
        ["Kernel", link(edit.solution)],
        ["Launch range", `${domain.minimum} to ${domain.maximum}, neutral ${domain.neutral}`],
        [
          "Bench override",
          h("code", { text: `${edit.override.bench_option} ${edit.override.value}` }),
        ],
      ]),
    );
    out.push(h("h3", { text: "Legality and guard trace" }), traceList(edit.legality.trace));
    if (!edit.measurement)
      out.push(h("p", { class: "muted", text: "Not measured: no benchmark guard has run." }));
    out.push(h("h3", { text: "Predicted and measured" }));
    out.push(
      table(
        ["Backend", "Status", "Baseline", "Edited", "Change"],
        edit.prediction.backends.map(row => [
          row.backend,
          row.status,
          micro(row.base_us),
          micro(row.edit_us),
          percent(row.predicted_delta_pct),
        ]),
      ),
    );
    for (const row of edit.prediction.backends) {
      if (row.status !== "ok" && row.detail)
        out.push(h("p", { class: "muted", text: `${row.backend}: ${row.detail}` }));
    }
    const measured = edit.measurement;
    if (measured) {
      const preview = measured.verifier !== "bench";
      out.push(
        table(null, [
          ["Evidence", preview ? "fixture timings (preview, never exported)" : "hipblaslt-bench"],
          ["Decision", `${measured.decision}${measured.detail ? ": " + measured.detail : ""}`],
          measured.baseline_median_us != null && [
            "Baseline median",
            micro(measured.baseline_median_us),
          ],
          measured.edited_median_us != null && ["Edited median", micro(measured.edited_median_us)],
          measured.delta_pct != null && [
            "Measured change",
            `${percent(measured.delta_pct)} (speedup ${measured.speedup.toFixed(3)}x)`,
          ],
          edit.agreement && [
            "Forecast",
            `${edit.prediction.forecast}, measured ${edit.agreement === "agree" ? "agrees" : "disagrees"}`,
          ],
          measured.sd_log && [
            "Spread",
            `baseline ${(100 * measured.sd_log.baseline).toFixed(2)}%, edited ${(100 * measured.sd_log.edited).toFixed(2)}%, limit ${show(measured.max_spread_pct)}%`,
          ],
          measured.pairs_us && [
            "Timing pairs",
            measured.pairs_us
              .map(pair => `${number(pair.baseline)}/${number(pair.edited)}`)
              .join("  "),
          ],
          measured.device && [
            "Device",
            `${measured.device.id}: ${measured.device.name || "unnamed"}`,
          ],
          measured.installed_solution_index != null && [
            "Installed index",
            measured.installed_solution_index,
          ],
          ["Relaunches", measured.relaunches || 0],
          ["Overlay row", measured.exported ? "exported" : "not exported"],
          ["Measurement digest", h("code", { text: measured.measurement_sha256.slice(0, 16) })],
        ]),
      );
    }
    out.push(h("h3", { text: "Test this edit" }));
    const results = h("div");
    const refresh = to => {
      const items = [itemOf(edit, to)];
      const planned = to === edit.to;
      results.replaceChildren(
        !edit.measurable &&
          h("p", {
            class: "muted",
            text: "The planner marks this edit illegal or not expressible at launch; a run will refuse it.",
          }),
        !planned &&
          h("p", {
            class: "muted",
            text: `${to} is not the planned target. The preview command replans the row and checks its legality.`,
          }),
        ...commandBlocks(items),
        copyBlock("Edit spec (JSON)", JSON.stringify(editSpec(items), null, 2)),
        copyBlock(
          "Agent context: this edit's subgraph (JSON)",
          JSON.stringify(context([edit.node], items), null, 2),
        ),
      );
    };
    const control = targetControl(
      domain,
      edit.to,
      to => {
        addToBatch(itemOf(edit, to));
      },
      "Add to batch",
    );
    control.querySelector("input").addEventListener("input", event => {
      const to = Number(event.target.value);
      if (Number.isInteger(to) && to >= domain.minimum && to <= domain.maximum && to !== edit.from)
        refresh(to);
    });
    out.push(control, results);
    refresh(edit.to);
    if (measured && measured.commands && measured.commands.baseline) {
      const prefix = measured.device ? `HIP_VISIBLE_DEVICES=${measured.device.id} ` : "";
      out.push(h("h3", { text: "Recorded benchmark launches" }));
      for (const stage of ["baseline", "edited"]) {
        out.push(
          copyBlock(
            `${stage} launch (GPU)`,
            prefix + ["hipblaslt-bench", ...measured.commands[stage]].map(quote).join(" "),
          ),
        );
      }
    }
    return out;
  }

  function inspectParameter(node) {
    const domain = G.domains.get(node.name);
    const edits = G.editsOf.get(node.id) || [];
    const stops = G.out.get(node.id).filter(edge => edge.type === "blocked_by");
    const out = [
      h("p", { class: "kind", text: "Launch parameter" }),
      h("h2", { text: `${node.name} on kernel #${G.nodes.get(node.solution).solution_index}` }),
      h("p", { text: domain.description }),
    ];
    out.push(
      table(null, [
        ["Kernel", link(node.solution)],
        [
          "Stored value",
          node.stored == null
            ? "unknown without the logic file"
            : node.automatic
              ? `${node.stored} (automatic, resolved per launch)`
              : node.stored,
        ],
        [
          "Launch value",
          node.launch_values.length
            ? node.launch_values
                .map(
                  entry =>
                    `${entry.value} on row${entry.rows.length === 1 ? "" : "s"} ${entry.rows.join(", ")}`,
                )
                .join("; ")
            : "not resolved",
        ],
        [
          "Launch override",
          node.supported == null
            ? "unknown"
            : node.supported
              ? `supported (${domain.support_flag})`
              : `not supported: the kernel does not set ${domain.support_flag}`,
        ],
        [
          "Domain",
          `${domain.minimum} to ${domain.maximum}; neutral ${domain.neutral}; alternative ${domain.alternative}` +
            (domain.automatic == null ? "" : `; automatic ${domain.automatic}`),
        ],
        ["Bench option", h("code", { text: domain.bench_option })],
        ["Overlay column", h("code", { text: domain.cache_column })],
      ]),
    );
    out.push(h("h3", { text: "Couples to" }));
    out.push(
      table(
        ["Target", "Relation"],
        G.out
          .get(node.id)
          .filter(edge => ["couples_to", "constrains"].includes(edge.type))
          .map(edge => [
            link(edge.target),
            edge.type === "couples_to"
              ? edge.relation
              : `guard${edge.limit == null ? "" : ", limit " + (edge.target.endsWith("workspace") ? bytes(edge.limit) : edge.limit)}`,
          ]),
      ),
    );
    if (stops.length) {
      out.push(h("h3", { text: "Blocked rows" }));
      out.push(
        table(
          ["Guard", "Rows", "Reason"],
          stops.map(edge => [link(edge.target), edge.rows.join(", "), edge.reason]),
        ),
      );
    }
    out.push(h("h3", { text: "Edits of this parameter" }), editList(edits));
    const launches = node.launch_values.flatMap(entry =>
      entry.rows.map(row => ({ row, from: entry.value })),
    );
    if (launches.length) {
      out.push(h("h3", { text: "Propose another value" }));
      out.push(
        h("p", {
          class: "muted",
          text: `Adds one edit per row of this kernel to the batch (${launches.length} row${launches.length === 1 ? "" : "s"}); rows already at the value are skipped.`,
        }),
      );
      out.push(
        targetControl(
          domain,
          domain.alternative,
          to => {
            for (const launch of launches) {
              if (launch.from === to) continue;
              const edit = edits.find(candidate => candidate.exact_index === launch.row) || null;
              addToBatch({ row: launch.row, param: node.name, from: launch.from, to, edit }, true);
            }
            showTab("batch");
          },
          "Add rows to batch",
        ),
      );
    }
    return out;
  }

  function inspectSolution(node) {
    const edits = G.editsOf.get(node.id) || [];
    const out = [
      h("p", { class: "kind", text: "Incumbent kernel" }),
      h("h2", { text: `Logic slot #${node.solution_index}` }),
    ];
    out.push(
      table(null, [
        ["Solution UID", h("code", { text: node.solution_id || "none" })],
        node.installed_index != null && ["Installed index", node.installed_index],
        [
          "Rows",
          node.rows.map(row => link("problem:" + row, `row ${row}`)).flatMap(item => [item, " "]),
        ],
        node.equivalent.length && ["Same signature as", node.equivalent.join(", ")],
        [
          "Launch parameters",
          G.out
            .get(node.id)
            .filter(edge => edge.type === "configures")
            .map(edge => link(edge.target))
            .flatMap(item => [item, " "]),
        ],
      ]),
    );
    out.push(
      h("h3", {
        text: `Kernel configuration${node.config_source ? " (from the " + node.config_source + ")" : ""}`,
      }),
    );
    const entries = Object.entries(node.config);
    out.push(
      entries.length
        ? table(
            null,
            entries.map(([name, value]) => [name, show(value)]),
          )
        : h("p", {
            class: "muted",
            text: "The solution name does not spell out its tile geometry. Pass --logic to read it from the logic file.",
          }),
    );
    out.push(
      h("h3", { text: "Names" }),
      h("div", { class: "names mono", text: node.solution_name || "none" }),
      h("div", { class: "names mono", text: node.kernel_name || "none" }),
    );
    out.push(h("h3", { text: "Edits on this kernel" }), editList(edits));
    return out;
  }

  function inspectProblem(node) {
    const type = G.graph.problem_type,
      bench = type.bench || {};
    const edits = G.editsOf.get(node.id) || [];
    const launch = node.launch;
    const out = [
      h("p", { class: "kind", text: "Problem" }),
      h("h2", { text: `Exact row ${node.exact_index}: ${node.label}` }),
    ];
    out.push(
      table(null, [
        ["M, N, K, batch", `${node.m}, ${node.n}, ${node.k}, ${node.batch}`],
        ["Transpose A, B", `${bench.transA || "?"}, ${bench.transB || "?"}`],
        [
          "Types A, B, C, compute",
          [bench.a_type, bench.b_type, bench.c_type, bench.compute_type]
            .map(name => name || "?")
            .join(", "),
        ],
        ["Architecture", node.arch],
        ["Incumbent kernel", link(node.solution)],
        node.baseline_us != null && [
          "Baseline median",
          `${micro(node.baseline_us)} (${number(node.gflops)} GFLOPS as the bench counts)`,
        ],
        node.logic_efficiency != null && ["Logic file metric", node.logic_efficiency],
        !node.planned && ["Plan", "no edit and no refusal recorded for this row"],
      ]),
    );
    out.push(h("h3", { text: "Launch geometry" }));
    out.push(
      launch
        ? table(
            null,
            [
              [
                link("derived:tile_grid"),
                `${launch.tiles[0]} x ${launch.tiles[1]} tiles x batch = ${number(launch.tile_grid)}`,
              ],
              [
                "Partial tiles",
                `${launch.partial_tiles[0] ? "M" : ""}${launch.partial_tiles[1] ? " N" : ""}`.trim() ||
                  "none",
              ],
              ["Split", launch.split == null ? "unknown" : launch.split],
              [link("derived:workgroups"), launch.workgroups],
              [
                link("derived:grid_occupancy"),
                launch.grid_occupancy == null
                  ? "unknown"
                  : `${number(launch.grid_occupancy)} per CU of ${G.graph.source.compute_units.value} (${G.graph.source.compute_units.source})`,
              ],
              [link("derived:summation_loops"), launch.summation_loops],
            ].map(row => row.map(cell => (typeof cell === "number" ? number(cell) : cell))),
          )
        : h("p", { class: "muted", text: "Unknown: the kernel's tile geometry is not available." }),
    );
    const stops = [...G.out.get(node.id), ...G.out.get(node.solution)].filter(
      edge => edge.type === "blocked_by" && edge.rows && edge.rows.includes(node.exact_index),
    );
    for (const edge of G.out.get(node.solution).filter(item => item.type === "configures")) {
      stops.push(
        ...G.out
          .get(edge.target)
          .filter(
            item => item.type === "blocked_by" && item.rows && item.rows.includes(node.exact_index),
          ),
      );
    }
    if (stops.length) {
      out.push(h("h3", { text: "Refused by the planner" }));
      out.push(
        table(
          ["Where", "Guard", "Reason"],
          stops.map(edge => [link(edge.source), link(edge.target), edge.reason]),
        ),
      );
    }
    out.push(h("h3", { text: "Edits for this problem" }), editList(edits));
    return out;
  }

  function inspectRule(node) {
    const record = G.constraints.get(node.id);
    const out = [
      h("p", {
        class: "kind",
        text:
          node.type === "constraint"
            ? `Guard · ${node.stage} stage`
            : `Derived quantity · ${node.source}`,
      }),
      h("h2", { text: node.label }),
      h("p", { text: node.description }),
    ];
    if (node.formula) out.push(h("p", null, h("code", { text: node.formula })));
    const incoming = G.incoming.get(node.id);
    if (node.type === "constraint") {
      out.push(
        table(null, [
          ["Passed", record.passed],
          ["Failed", record.failed],
          ["Not evaluated", record.not_evaluated],
        ]),
      );
      const stops = incoming.filter(edge => edge.type === "blocked_by");
      if (stops.length) {
        out.push(h("h3", { text: `Blocked here (${stops.length})` }));
        out.push(
          table(
            ["Source", "Reason"],
            stops.map(edge => {
              const edit = G.edits.get(edge.source);
              return [
                edit
                  ? link(
                      edit.node,
                      `${edit.label} ${edit.from}→${edit.to} @ ${G.nodes.get(edit.problem).label}`,
                    )
                  : link(edge.source),
                edge.reason + (edge.rows ? ` (rows ${edge.rows.join(", ")})` : ""),
              ];
            }),
          ),
        );
      }
    } else {
      const moves = incoming.filter(edge => edge.type === "perturbs");
      const format = node.id.endsWith("workspace") ? bytes : show;
      out.push(h("h3", { text: `Edits that change it (${moves.length})` }));
      out.push(
        table(
          ["Edit", "Before", "After", "Status"],
          moves.map(edge => {
            const edit = G.edits.get(edge.source);
            return [
              link(
                edit.node,
                `${edit.label} ${edit.from}→${edit.to} @ ${G.nodes.get(edit.problem).label}`,
              ),
              format(edge.before),
              format(edge.after),
              badge(edit.status),
            ];
          }),
        ),
      );
    }
    return out;
  }

  function inspectOutcome(node) {
    const edits = G.graph.edits.filter(edit => edit.status === node.status);
    edits.sort(
      (first, second) =>
        ((first.measurement && first.measurement.delta_pct) || 0) -
        ((second.measurement && second.measurement.delta_pct) || 0),
    );
    return [
      h("p", { class: "kind", text: "Outcome" }),
      h("h2", { text: `${node.label} (${edits.length})` }),
      editList(edits),
      copyBlock(
        "Agent context: these edits and their dependencies (JSON)",
        JSON.stringify(context([node.id]), null, 2),
      ),
    ];
  }

  function renderInspector() {
    const panel = $("inspect");
    const node = state.selected && G.nodes.get(state.selected);
    if (!node) {
      panel.replaceChildren(
        h("p", {
          class: "muted",
          text: "Select a node to trace it: what it depends on, which guards it meets and how to test it. Double-click a node to show only its dependencies and effects.",
        }),
      );
      return;
    }
    const edit = G.edits.get(node.id);
    const body = edit
      ? inspectEdit(edit)
      : node.type === "parameter"
        ? inspectParameter(node)
        : node.type === "solution"
          ? inspectSolution(node)
          : node.type === "problem"
            ? inspectProblem(node)
            : node.type === "outcome"
              ? inspectOutcome(node)
              : inspectRule(node);
    if (!edit && node.type !== "outcome") {
      body.push(
        copyBlock(
          "Agent context: this node's subgraph (JSON)",
          JSON.stringify(context([node.id]), null, 2),
        ),
      );
    }
    panel.replaceChildren(...body);
    panel.scrollTop = 0;
  }

  // Batch ---------------------------------------------------------------------------

  function addToBatch(item, quiet) {
    if (item.to === item.from) return;
    state.batch.set(`${item.row}:${item.param}`, item);
    $("batch-count").textContent = state.batch.size;
    renderBatch();
    if (!quiet) {
      showTab("batch");
      render();
    }
  }

  function renderBatch() {
    const panel = $("batch");
    const items = [...state.batch.values()].sort(
      (first, second) => first.row - second.row || first.param.localeCompare(second.param),
    );
    $("batch-count").textContent = items.length;
    if (!items.length) {
      panel.replaceChildren(
        h("p", {
          class: "muted",
          text: "No edits selected. Open an edit or a launch parameter and add it here to compose one run.",
        }),
      );
      return;
    }
    const rows = items.map(item => {
      const domain = G.domains.get(item.param);
      const planned = item.edit && item.edit.to === item.to;
      const input = h("input", {
        type: "number",
        min: domain.minimum,
        max: domain.maximum,
        step: 1,
        value: item.to,
        "aria-label": `Target for ${item.row}:${item.param}`,
        onchange: event => {
          const to = Number(event.target.value);
          if (
            Number.isInteger(to) &&
            to >= domain.minimum &&
            to <= domain.maximum &&
            to !== item.from
          )
            item.to = to;
          renderBatch();
        },
      });
      return [
        item.edit ? link(item.edit.node, `${item.row}:${item.param}`) : `${item.row}:${item.param}`,
        String(item.from),
        input,
        planned ? badge(item.edit.status) : h("span", { class: "muted", text: "unplanned" }),
        h("button", {
          type: "button",
          text: "×",
          title: "Remove from the batch",
          "aria-label": `Remove ${item.row}:${item.param}`,
          onclick: () => {
            state.batch.delete(`${item.row}:${item.param}`);
            renderBatch();
            render();
          },
        }),
      ];
    });
    const unplanned = items.some(item => !(item.edit && item.edit.to === item.to));
    panel.replaceChildren(
      h("h3", { text: `Edits in this batch (${items.length})` }),
      table(["--edit", "From", "To", "Plan", ""], rows),
      h(
        "div",
        { class: "row" },
        h("button", {
          type: "button",
          text: "Clear batch",
          onclick: () => {
            state.batch.clear();
            renderBatch();
            render();
          },
        }),
      ),
      unplanned &&
        h("p", {
          class: "muted",
          text: "Unplanned targets have no legality verdict or forecast yet. The preview command replans those rows on the CPU.",
        }),
      h("h3", { text: "Commands" }),
      h("p", {
        class: "muted",
        text: `Run from the ${G.graph.command_template.cwd}. Each command queues exactly the listed edits.`,
      }),
      ...commandBlocks(items),
      h("h3", { text: "For an agent" }),
      copyBlock("Edit spec (JSON)", JSON.stringify(editSpec(items), null, 2)),
      copyBlock(
        "Agent context: the batch's subgraph (JSON)",
        JSON.stringify(
          context(
            items.filter(item => item.edit).map(item => item.edit.node),
            items,
          ),
          null,
          2,
        ),
      ),
    );
  }

  // Structure -------------------------------------------------------------------------

  function renderStructure() {
    const graph = G.graph,
      source = graph.source,
      summary = graph.summary_index;
    const environment = source.environment;
    const out = [
      h("p", { class: "kind", text: "Optimization graph" }),
      h("h2", { text: graph.title }),
    ];
    out.push(
      table(null, [
        ["Logic file", h("span", { class: "mono", text: source.logic_file })],
        ["Architecture", source.arch],
        [
          "Compute units",
          source.compute_units.value == null
            ? "unknown"
            : `${source.compute_units.value} (${source.compute_units.source})`,
        ],
        environment && [
          "Device",
          [...new Set(environment.devices.map(device => device.name || "unnamed"))].join(", ") +
            ` x ${environment.devices.length}`,
        ],
        environment && ["hipBLASLt build", environment.hipblaslt_build || "unknown"],
        [
          "Evidence",
          source.verifier === "bench"
            ? "hipblaslt-bench measurements"
            : source.verifier === "fixture"
              ? "fixture timings: a preview, not a measurement"
              : "plan and forecasts only",
        ],
        [
          "Queue",
          `${source.queued} of ${graph.edits.length} edits` +
            (source.limit == null ? "" : `, limit ${source.limit}`) +
            (source.selection ? `, selected ${source.selection.join(" ")}` : ""),
        ],
        [
          "Kernel state",
          source.logic
            ? `logic file (${source.logic.exact_rows} exact rows, ${source.logic.solutions} solutions)`
            : "decoded from solution names; pass --logic for stored state",
        ],
        ["Graph", `${graph.nodes.length} nodes, ${graph.edges.length} edges`],
      ]),
    );
    const pick = item => {
      if (item.constraint) select(item.constraint);
      else if (item.regime) {
        state.family = item.regime.parameter;
        $("family").value = state.family;
        select(item.regime.quantity);
      }
    };
    const findings = (items, empty) =>
      items.length
        ? items.map(item =>
            h("button", {
              type: "button",
              class: "finding",
              text: item.summary,
              disabled: !(item.constraint || item.regime),
              onclick: () => pick(item),
            }),
          )
        : [h("p", { class: "muted", text: empty })];
    out.push(
      h("h3", { text: "Where edits stop or lose" }),
      ...findings(summary.bottlenecks, "Nothing blocked and no losing regime."),
    );
    out.push(
      h("h3", { text: "Where edits win" }),
      ...findings(summary.opportunities, "No measured win."),
    );
    if (summary.regimes.length) {
      out.push(h("h3", { text: "Outcomes by grid occupancy (workgroups per compute unit)" }));
      out.push(
        table(
          ["Edit", "Occupancy", "Edits", "Win", "Loss", "Flat", "Stopped", "Median"],
          summary.regimes.map(regime => {
            const counts = regime.statuses;
            const stopped =
              (counts.blocked || 0) +
              (counts.skipped || 0) +
              (counts.illegal || 0) +
              (counts.error || 0);
            return [
              `${G.domains.get(regime.parameter).label} ${regime.direction}`,
              regime.bucket,
              regime.edits,
              counts.win || 0,
              counts.loss || 0,
              counts.unresolved || 0,
              stopped,
              percent(regime.median_delta_pct),
            ];
          }),
        ),
      );
    }
    const prediction = summary.prediction;
    out.push(h("h3", { text: "Forecasts" }));
    out.push(
      table(null, [
        ["Edits with a forecast", `${prediction.forecasts} of ${graph.edits.length}`],
        [
          "Direction agrees with measurement",
          prediction.compared
            ? `${prediction.agree} of ${prediction.compared}`
            : "nothing to compare",
        ],
        prediction.median_abs_error_pct != null && [
          "Median absolute error",
          number(prediction.median_abs_error_pct) + " points",
        ],
        prediction.hardware_mismatch && [
          "Hardware model",
          `scorer ${prediction.modeled_compute_units} CUs, device ${prediction.device_compute_units} CUs`,
        ],
      ]),
    );
    if (summary.next_edits.length) {
      out.push(h("h3", { text: "Untested edits, most promising forecast first" }));
      out.push(
        table(
          ["Edit", "Forecast", ""],
          summary.next_edits.slice(0, 12).map(item => {
            const edit = G.edits.get(item.edit);
            return [
              link(
                item.edit,
                `${edit.label} ${edit.from}→${edit.to} @ ${G.nodes.get(edit.problem).label}`,
              ),
              percent(item.predicted_delta_pct),
              h("button", { type: "button", text: "Add", onclick: () => addToBatch(itemOf(edit)) }),
            ];
          }),
        ),
      );
    }
    out.push(h("h3", { text: "Run commands" }));
    out.push(h("p", { class: "muted", text: `Run from the ${graph.command_template.cwd}.` }));
    for (const command of graph.runnable_commands) {
      if (command.edits.length) break;
      out.push(
        copyBlock(`${command.title}${command.requires_gpu ? " (GPU)" : " (CPU)"}`, command.shell),
      );
    }
    $("structure").replaceChildren(...out);
  }

  // Controls ------------------------------------------------------------------------

  function showTab(name) {
    state.tab = name;
    for (const button of $("tabs").querySelectorAll("button"))
      button.setAttribute("aria-pressed", String(button.dataset.tab === name));
    for (const section of ["structure", "inspect", "batch"]) $(section).hidden = section !== name;
    if ($("drawer").hidden) toggleDrawer();
  }

  function toggleDrawer() {
    const drawer = $("drawer");
    drawer.hidden = !drawer.hidden;
    $("drawer-toggle").setAttribute("aria-expanded", String(!drawer.hidden));
    applyCamera();
  }

  function load(position) {
    G = index(graphs[position]);
    Object.assign(state, { selected: null, focus: false, family: "all", batch: new Map() });
    $("title").textContent = G.graph.title;
    $("title").title = G.graph.title;
    $("family").replaceChildren(
      h("option", { value: "all", text: "All" }),
      ...G.graph.parameter_domains.map(domain =>
        h("option", { value: domain.name, text: `${domain.label} (${domain.name})` }),
      ),
    );
    $("focus").disabled = true;
    $("focus").setAttribute("aria-pressed", "false");
    renderStructure();
    renderInspector();
    renderBatch();
    render(true);
  }

  function start() {
    const canvas = $("canvas");
    $("status").replaceChildren(...FILTERS.map(([value, text]) => h("option", { value, text })));
    $("order").replaceChildren(...ORDERS.map(([value, text]) => h("option", { value, text })));
    $("edge-types").replaceChildren(
      ...Object.entries(EDGES).map(([type, [text, on]]) =>
        h(
          "label",
          null,
          h("input", {
            type: "checkbox",
            value: type,
            checked: on,
            onchange: event => {
              if (event.target.checked) state.types.add(type);
              else state.types.delete(type);
              render();
            },
          }),
          text,
        ),
      ),
      h("p", {
        text: "A selected node always shows every edge of its own dependencies and effects.",
      }),
    );
    if (graphs.length > 1) {
      $("run").hidden = false;
      $("run").replaceChildren(
        ...graphs.map((graph, position) =>
          h("option", { value: position, text: `${position + 1}. ${graph.title}` }),
        ),
      );
      $("run").onchange = event => load(Number(event.target.value));
    }
    $("status").onchange = event => {
      state.status = event.target.value;
      render(true);
    };
    $("family").onchange = event => {
      state.family = event.target.value;
      render(true);
    };
    $("order").onchange = event => {
      state.order = event.target.value;
      render(true);
    };
    $("search").oninput = event => {
      state.query = event.target.value.trim().toLowerCase();
      render(true);
    };
    $("focus").onclick = () => select(state.selected, !state.focus);
    $("fit").onclick = () => fit(true);
    $("width").onclick = () => fit(false);
    $("zoom-in").onclick = () => zoom(1.25);
    $("zoom-out").onclick = () => zoom(0.8);
    $("drawer-toggle").onclick = toggleDrawer;
    $("tabs").onclick = event => {
      if (event.target.dataset.tab) showTab(event.target.dataset.tab);
    };

    let drag = null;
    canvas.addEventListener("pointerdown", event => {
      if (event.button !== 0) return;
      drag = { x: event.clientX, y: event.clientY, left: camera.x, top: camera.y, moved: false };
    });
    canvas.addEventListener("pointermove", event => {
      if (!drag) return;
      const dx = event.clientX - drag.x,
        dy = event.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 4) return;
      if (!drag.moved) {
        drag.moved = true;
        canvas.setPointerCapture(event.pointerId);
        canvas.classList.add("dragging");
      }
      camera.x = drag.left + dx;
      camera.y = drag.top + dy;
      applyCamera();
    });
    const release = event => {
      if (drag && !drag.moved && event.type === "pointerup") {
        const target = event.target.closest(".node");
        select(target ? target.dataset.id : null, target ? undefined : false);
      }
      drag = null;
      canvas.classList.remove("dragging");
    };
    canvas.addEventListener("pointerup", release);
    canvas.addEventListener("pointercancel", release);
    canvas.addEventListener("dblclick", event => {
      const target = event.target.closest(".node");
      if (target) select(target.dataset.id, true);
    });
    canvas.addEventListener(
      "wheel",
      event => {
        event.preventDefault();
        const box = canvas.getBoundingClientRect();
        if (event.ctrlKey || event.metaKey)
          zoom(Math.exp(-event.deltaY * 0.01), event.clientX - box.left, event.clientY - box.top);
        else {
          camera.x -= event.shiftKey ? event.deltaY : event.deltaX;
          camera.y -= event.shiftKey ? 0 : event.deltaY;
          applyCamera();
        }
      },
      { passive: false },
    );
    document.addEventListener("keydown", event => {
      if (event.target.matches("input, select, textarea")) return;
      if (event.key === "Escape") select(null, false);
      else if (event.key === "/") {
        event.preventDefault();
        $("search").focus();
      } else if (event.key === "f") fit(true);
      else if (event.key === "w") fit(false);
      else if (event.key === "+" || event.key === "=") zoom(1.25);
      else if (event.key === "-") zoom(0.8);
    });
    new ResizeObserver(() => {
      if (scene) applyCamera();
    }).observe(canvas);
    load(0);
  }

  // For scripts and agents that drive the page instead of clicking through it.
  window.kintsugiGraph = {
    graph: () => G.graph,
    select,
    neighborhood: id => {
      const part = neighborhood(id);
      return { nodes: [...part.nodes], edges: [...part.edges] };
    },
    compose: selectors =>
      compose(selectors.map(name => itemOf(G.graph.edits.find(edit => edit.selector === name)))),
    visible: () => [...visible],
  };
  start();
})();
