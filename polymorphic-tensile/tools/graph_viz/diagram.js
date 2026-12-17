"use strict";

const byId = id => document.getElementById(id);
const network = byId("network");
const drawing = byId("drawing");
const tooltip = byId("tooltip");
const kinds = {
  parameter: ["Parameter", "#3764b2", "M-6 -6H6V6H-6Z"],
  runtime: ["Runtime arg", "#c36122", "M0 -8L8 0L0 8L-8 0Z"],
  feature: ["Feature", "#7853bd", "M-7 0L-4 -6H4L7 0L4 6H-4Z"],
  mechanism: ["Mechanism", "#058478", "M-7 0a7 7 0 1 0 14 0a7 7 0 1 0 -14 0"],
  regime: ["Regime", "#a07c0a", "M0 -7L7 6H-7Z"],
  other: ["Derived / policy", "#647888", "M-7 -2H-2V-7H2V-2H7V2H2V7H-2V2H-7Z"],
};
const families = {
  constraint: ["Constraint", "#bd5632", "5 3"],
  derivation: ["Derivation", "#4369b5", ""],
  codegen: ["Codegen", "#596b7d", "2 3"],
  perf: ["Performance", "#007f6d", ""],
  substitution: ["Substitution", "#8352ba", "8 4"],
  empirical: ["Empirical", "#9c7317", "2 4"],
};

function kind(node) {
  if (["runtime_arg", "derived_runtime"].includes(node.kind)) return "runtime";
  if (node.kind === "tunable") return "parameter";
  return Object.hasOwn(kinds, node.kind) ? node.kind : "other";
}

function family(edge) {
  if (edge.type === "performance") return "perf";
  if (edge.type.endsWith("codegen")) return "codegen";
  if (edge.type.endsWith("derivation")) return "derivation";
  return Object.hasOwn(families, edge.type) ? edge.type : "constraint";
}

function svg(tag, attrs, text) {
  const item = document.createElementNS(network.namespaceURI, tag);
  for (const [name, value] of Object.entries(attrs)) item.setAttribute(name, value);
  if (text != null) item.textContent = text;
  return item;
}

function icon(key) {
  const item = svg("svg", {width: 15, height: 15, viewBox: "-9 -9 18 18", "aria-hidden": true});
  item.append(svg("path", {d: kinds[key][2], fill: kinds[key][1], stroke: "none"}));
  return item;
}

function swatch(key) {
  const [, color, dash] = families[key];
  const item = svg("svg", {width: 22, height: 10, viewBox: "0 0 22 10", "aria-hidden": true});
  item.append(svg("path", {d: "M0 5H22", stroke: color, "stroke-width": 2.4, "stroke-dasharray": dash}));
  return item;
}

function drawLegend() {
  byId("kinds").replaceChildren(el("b", "Nodes"));
  for (const [key, [label]] of Object.entries(kinds)) {
    const item = el("span", label);
    item.prepend(icon(key));
    byId("kinds").append(item);
  }
  byId("types").replaceChildren(el("b", "Edges"));
  for (const [key, [label]] of Object.entries(families)) {
    const item = button(label, () => {
      if (visibleTypes.has(key)) visibleTypes.delete(key);
      else visibleTypes.add(key);
      state.page = 0;
      if (state.edge && !visibleTypes.has(family(graph.edges.get(state.edge)))) state.edge = null;
      render();
    });
    item.dataset.family = key;
    item.prepend(swatch(key));
    item.setAttribute("aria-pressed", visibleTypes.has(key));
    item.title = `Toggle ${label.toLowerCase()} edges`;
    byId("types").append(item);
  }
}

const magnitude = edge => edge.magnitude?.form ?? edge.magnitude;
const compact = (text, length) => text.length <= length ? text : text.slice(0, length - 1) + "…";
const evidenceOf = edge => edge.provenance ?? edge.evidence ?? "Not supplied";
const confidence = edge => edge.confidence ?? (state.source === "codex" ? "hypothesis" : "not rated");

function edgeText(edge) {
  if (edge.sign != null) return `${edge.sign} ${magnitude(edge)}`;
  return edge.type.replaceAll("_", " ");
}

function edgeTip(edge) {
  return [edge.id, `${edge.type} · Confidence: ${confidence(edge)}`,
    edge.confidence_basis && `Basis: ${edge.confidence_basis}`,
    magnitude(edge) && `Magnitude: ${edge.sign ?? ""} ${magnitude(edge)}`,
    edge.regime && `Regime: ${pretty(edge.regime)}`,
    `Provenance: ${compact(pretty(evidenceOf(edge)), 580)}`].filter(Boolean).join("\n");
}

function showTip(target, pageX, pageY) {
  const {nodeId, edgeId} = target.dataset;
  if (nodeId) {
    const node = graph.nodes.get(nodeId);
    tooltip.textContent = [node.id, node.kind, node.meaning ?? node.expr ?? node.packed].filter(Boolean).join("\n");
  } else {
    tooltip.textContent = edgeTip(graph.edges.get(edgeId));
  }
  tooltip.hidden = false;
  tooltip.style.left = Math.max(8, Math.min(pageX + 13, innerWidth - tooltip.offsetWidth - 10)) + "px";
  tooltip.style.top = Math.max(8, Math.min(pageY + 13, innerHeight - tooltip.offsetHeight - 10)) + "px";
}

function vertex(node, position, impact) {
  const selected = node.id === state.node;
  const lit = impact.roots.has(node.id);
  const [, color, shape] = kinds[kind(node)];
  const group = svg("g", {
    class: "vertex", transform: `translate(${position.left} ${position.top})`,
    "data-node-id": node.id, "data-kind": node.kind, "data-reached": impact.nodes.has(node.id),
    role: "button", "aria-label": `${node.id} · ${node.kind}`, tabindex: state.all ? -1 : 0,
  });
  if (state.all) {
    if (selected || lit) group.append(svg("circle", {r: 10, fill: "#c7fff0", stroke: "#134243", "stroke-width": 2}));
    group.append(svg("path", {d: shape, class: "body", transform: "scale(.69)", fill: color, stroke: "white"}));
    if (impact.nodes.size && !impact.nodes.has(node.id) && !selected) group.setAttribute("opacity", .23);
    return group;
  }
  const {width, height} = position;
  const paint = selected ? "#153c47" : "#fff";
  const emphasized = lit || impact.nodes.has(node.id);
  const outline = emphasized ? "#067968" : color;
  const box = {x: -width / 2, y: -height / 2, width, height, rx: 9};
  if (selected || lit) group.append(svg("rect", {...box, fill: "none", stroke: "#c9e6e1", "stroke-width": 10}));
  group.append(svg("rect", {...box, class: "body", fill: paint, stroke: selected ? paint : outline,
    "stroke-opacity": selected || emphasized ? 1 : .52, "stroke-width": emphasized ? 2.4 : 1.3}));
  if (selected) group.append(svg("circle", {cx: -width / 2 + 20, cy: 0, r: 10, fill: "white"}));
  group.append(svg("path", {d: shape, transform: `translate(${-width / 2 + 20} 0)`, fill: color}));
  const max = Math.floor((width - 45) / 7.9);
  const label = compact(node.id, max * 2);
  const lines = label.length > max ? [label.slice(0, max), label.slice(max)] : [label];
  lines.forEach((line, index) => group.append(svg("text", {x: -width / 2 + 36,
    y: 5 + (index - (lines.length - 1) / 2) * 16, fill: selected ? "white" : "#213748"}, line)));
  return group;
}

function wire(edge, path, impact, label, tip) {
  const [, color, dash] = families[family(edge)];
  const selected = state.edge === edge.id;
  const forced = impact.forced.has(edge.id);
  const affected = impact.edges.has(edge.id) || forced;
  const nearby = !impact.nodes.size && (edge.source === state.node || edge.target === state.node);
  const group = svg("g", {class: "edge", "data-edge-id": edge.id, "data-type": edge.type,
    "data-impact": forced ? "forced" : affected ? "possible" : "none", role: "button",
    "aria-label": `${edge.id} · ${edgeText(edge)}`, tabindex: state.all ? -1 : 0});
  const bold = selected || forced;
  const opacity = state.all ? (bold ? 1 : nearby ? .85 : affected ? .42 : .07)
    : impact.nodes.size && !affected && !selected ? .38 : 1;
  group.setAttribute("opacity", opacity);
  const weight = bold ? 3.5 : state.all ? 1.1 : affected ? 2.5 : 1.7;
  group.append(svg("path", {d: path, class: "wire", fill: "none", stroke: color,
    "stroke-width": weight, "stroke-dasharray": dash}));
  if (!state.all) {
    group.append(svg("path", {d: path, fill: "none", stroke: "transparent", "stroke-width": 15}));
    if (edge.directed !== false && tip) {
      group.append(svg("path", {d: "M0 0L-9 -4.5V4.5Z", fill: color,
        transform: `translate(${tip.left} ${tip.top}) scale(${tip.direction} 1)`}));
    }
    const text = compact(edgeText(edge), 18);
    const width = Math.min(130, 15 + text.length * 6.9);
    group.append(svg("rect", {x: label.left - width / 2, y: label.top - 11, width, height: 22, rx: 6,
      fill: bold ? color : "#f6f9fa", stroke: color, "stroke-opacity": bold ? 1 : .22}));
    group.append(svg("text", {x: label.left, y: label.top + 4, "text-anchor": "middle", fill: bold ? "white" : color}, text));
  }
  return group;
}

function linkPage(links, limit) {
  const pages = Math.max(1, Math.ceil(links.length / limit));
  state.page = Math.min(state.page, pages - 1);
  const offset = state.page * limit;
  const page = links.slice(offset, offset + limit);
  const pager = byId("pager");
  pager.replaceChildren();
  if (pages > 1) {
    const prev = button("‹", () => { state.page--; drawGraph(); });
    const next = button("›", () => { state.page++; drawGraph(); });
    prev.setAttribute("aria-label", "Previous connections");
    next.setAttribute("aria-label", "Next connections");
    prev.disabled = !state.page;
    next.disabled = state.page + 1 === pages;
    pager.append(prev, el("span", `${offset + 1}–${offset + page.length} of ${links.length} edges`), next);
  } else pager.append(el("span", `${links.length} visible edges`));
  return page;
}

function drawPatternLinks(impact) {
  const links = [...impact.edges].map(id => graph.edges.get(id)).filter(edge => visibleTypes.has(family(edge)));
  const narrow = network.clientWidth < 590;
  const width = narrow ? 138 : 202;
  const gap = narrow ? 91 : 191;
  const page = linkPage(links, narrow ? 4 : 7);
  const span = 86 * page.length;
  const position = (index, total) => span * ((index + .5) / total - .5);
  const vertices = [];
  function column(field, direction) {
    const keys = [...new Set(page.map(edge => edge[field]))];
    const ports = new Map();
    keys.forEach((key, index) => {
      const top = position(index, keys.length);
      const group = page.filter(edge => edge[field] === key);
      vertices.push(vertex(graph.nodes.get(key), {left: direction * (gap + width / 2), top, width, height: 60}, impact));
      group.forEach((edge, order) => ports.set(edge.id, top + 48 * ((order + .5) / group.length - .5)));
    });
    return ports;
  }
  const starts = column("source", -1), ends = column("target", 1);
  page.forEach((edge, index) => {
    const start = starts.get(edge.id), end = ends.get(edge.id), top = position(index, page.length);
    const bend = (gap + 67) / 2;
    const path = `M${-gap} ${start} C${-bend} ${start} ${-bend} ${top} -67 ${top}H67 C${bend} ${top} ${bend} ${end} ${gap} ${end}`;
    drawing.append(wire(edge, path, impact, {left: 0, top}, {left: gap, top: end, direction: 1}));
  });
  drawing.append(...vertices);
  return {width: 2 * (width + gap) + 24, height: Math.max(150, span), middle: 0};
}

function drawNeighbors(edges, impact) {
  const links = edges.filter(edge => edge.source === state.node || edge.target === state.node);
  const rank = edge => edge.id === state.edge ? 0 : impact.forced.has(edge.id) ? 1
    : edge.type === "substitution" && impact.edges.has(edge.id) ? 2 : impact.direct.has(edge.id) ? 3
    : edge.layer !== "v1" ? 4 : impact.edges.has(edge.id) ? 5 : edge.type === "empirical" ? 7 : 6;
  links.sort((first, second) => rank(first) - rank(second));
  const narrow = network.clientWidth < 590;
  const page = linkPage(links, narrow ? 5 : 10);

  const groups = new Map();
  for (const edge of page) {
    const neighbor = edge.source === state.node ? edge.target : edge.source;
    if (!groups.has(neighbor)) groups.set(neighbor, []);
    groups.get(neighbor).push(edge);
  }
  const loops = groups.get(state.node) ?? [];
  groups.delete(state.node);
  const center = {left: 0, top: 0, width: 194, height: 64};
  const leaves = [...groups].sort(([, first], [, second]) =>
    Number(first[0].source === state.node) - Number(second[0].source === state.node));
  const split = narrow ? 0 : Math.ceil(leaves.length / 2);
  const vertices = [];
  let extent = 0;
  for (const direction of [-1, 1]) {
    const side = direction < 0 ? leaves.slice(0, split) : leaves.slice(split);
    const heights = side.map(([, bundle]) => Math.max(50, bundle.length * 26 + 14));
    const height = heights.reduce((total, value) => total + value + 35, 0);
    extent = Math.max(extent, height);
    let top = -height / 2;
    for (const [index, [key, bundle]] of side.entries()) {
      const position = {left: direction * 414, top: top + (heights[index] + 35) / 2, width: 190, height: heights[index]};
      top += heights[index] + 35;
      vertices.push(vertex(graph.nodes.get(key), position, impact));
      bundle.forEach((edge, parallel) => {
        const end = position.top + (parallel - (bundle.length - 1) / 2) * 26;
        const start = end * 46 / height;
        const path = `M${direction * 97} ${start} C${direction * 155} ${start} ${direction * 137} ${end} ${direction * 188} ${end}H${direction * 319}`;
        const arrow = edge.source === state.node ? {left: direction * 319, top: end, direction}
          : {left: direction * 102, top: start, direction: -direction};
        drawing.append(wire(edge, path, impact, {left: direction * 247, top: end}, arrow));
      });
    }
  }
  loops.forEach((edge, index) => {
    const top = -78 - 31 * index;
    drawing.append(wire(edge, `M-47 -32Q-74 ${top - 18} 0 ${top}Q74 ${top - 18} 47 -32`, impact, {left: 0, top}));
  });
  drawing.append(...vertices, vertex(graph.nodes.get(state.node), center, impact));
  return {width: narrow ? 624 : split && leaves.length > 1 ? 1040 : 640,
    height: Math.max(190 + loops.length * 62, extent), middle: narrow || leaves.length === 1 ? (split ? -206 : 206) : 0};
}

function drawAll(edges, impact) {
  const islands = new Map();
  for (const node of graph.nodes.values()) {
    const name = node.layer === "v1" ? node.subsystem : kinds[kind(node)][0];
    if (!islands.has(name)) islands.set(name, []);
    islands.get(name).push(node);
  }
  const columns = Math.ceil(Math.sqrt(islands.size * 1.35));
  const rows = Math.ceil(islands.size / columns);
  const positions = new Map();
  const labels = [];
  const vertices = [];
  [...islands].forEach(([name, group], index) => {
    const left = ((index % columns) - (columns - 1) / 2) * 230;
    const top = (Math.floor(index / columns) - (rows - 1) / 2) * 252;
    const radius = Math.max(40, Math.sqrt(group.length) * 8);
    labels.push(svg("text", {class: "island", x: left, y: top - radius - 14, "text-anchor": "middle"}, `${name} · ${group.length}`));
    group.forEach((node, order) => {
      const distance = radius * Math.sqrt(order / group.length);
      const angle = order * 2.399963;
      const position = {left: left + distance * Math.cos(angle), top: top + distance * Math.sin(angle)};
      positions.set(node.id, position);
      vertices.push(vertex(node, position, impact));
    });
  });
  const highlights = [];
  for (const edge of edges) {
    const start = positions.get(edge.source), end = positions.get(edge.target);
    const path = start === end ? `M${start.left} ${start.top}c-16 -17 16 -17 0 0`
      : `M${start.left} ${start.top}Q${(start.left + end.left) / 2 + 12} ${(start.top + end.top) / 2 - 16} ${end.left} ${end.top}`;
    const group = wire(edge, path, impact);
    if (edge.id === state.edge || impact.forced.has(edge.id)) highlights.push(group);
    else drawing.append(group);
  }
  drawing.append(...highlights, ...labels, ...vertices);
  byId("pager").replaceChildren(el("span", `${edges.length.toLocaleString()} visible edges`));
  return {width: columns * 230, height: rows * 252, middle: 0};
}

let bounds;
const camera = {scale: 1, left: 0, top: 0};

function moveCamera() {
  drawing.setAttribute("transform", `translate(${camera.left} ${camera.top}) scale(${camera.scale})`);
  tooltip.hidden = true;
}

function fit() {
  if (!bounds) return;
  camera.scale = Math.min(1.28, (network.clientWidth - 20) / bounds.width,
    Math.max(180, network.clientHeight - 90) / bounds.height);
  camera.left = network.clientWidth / 2 - bounds.middle * camera.scale;
  camera.top = network.clientHeight / 2 - 6;
  moveCamera();
}

function zoom(factor, left = network.clientWidth / 2, top = network.clientHeight / 2) {
  const scale = Math.max(.08, Math.min(8, camera.scale * factor));
  camera.left = left + (camera.left - left) * scale / camera.scale;
  camera.top = top + (camera.top - top) * scale / camera.scale;
  camera.scale = scale;
  moveCamera();
}

function drawGraph() {
  const impact = currentImpact();
  const edges = [...graph.edges.values()].filter(edge => visibleTypes.has(family(edge)));
  byId("caption").textContent = impact.caption;
  drawing.replaceChildren();
  bounds = state.all ? drawAll(edges, impact) : state.links ? drawPatternLinks(impact) : drawNeighbors(edges, impact);
  fit();
}

function diagramEvents() {
  function activate(target) {
    if (target.dataset.nodeId) inspectNode(target.dataset.nodeId);
    if (target.dataset.edgeId) inspectEdge(target.dataset.edgeId);
  }
  let drag;
  network.onpointerdown = event => {
    if (event.button !== 0) return;
    drag = {left: event.clientX, top: event.clientY, start: {...camera}, moved: false};
  };
  network.onpointermove = event => {
    if (!drag) return;
    const horizontal = event.clientX - drag.left, vertical = event.clientY - drag.top;
    if (!drag.moved && Math.hypot(horizontal, vertical) < 4) return;
    drag.moved = true;
    network.setPointerCapture(event.pointerId);
    camera.left = drag.start.left + horizontal;
    camera.top = drag.start.top + vertical;
    moveCamera();
  };
  network.onpointerup = event => {
    if (drag && !drag.moved) activate(event.target.closest(".vertex,.edge") ?? network);
    drag = null;
  };
  network.onpointercancel = network.onpointerleave = () => { drag = null; tooltip.hidden = true; };
  network.onwheel = event => {
    event.preventDefault();
    const box = network.getBoundingClientRect();
    zoom(event.deltaY < 0 ? 1.16 : 1 / 1.16, event.clientX - box.left, event.clientY - box.top);
  };
  network.onkeydown = event => {
    if (["Enter", " "].includes(event.key)) { event.preventDefault(); activate(event.target); }
  };
  network.onpointerover = network.onfocusin = event => {
    const target = event.target.closest(".vertex,.edge");
    if (!target || drag) return;
    const box = target.getBoundingClientRect();
    showTip(target, event.clientX ?? box.left, event.clientY ?? box.bottom);
  };
  network.onpointerout = network.onfocusout = () => { tooltip.hidden = true; };
  byId("in").onclick = () => zoom(1.25);
  byId("out").onclick = () => zoom(.8);
  byId("fit").onclick = fit;
  for (const mode of ["links", "focus", "all"]) {
    byId(mode).onclick = () => {
      state.all = mode === "all";
      state.links = mode === "links";
      state.page = 0;
      if (state.links) state.edge = null;
      render();
    };
  }
  new ResizeObserver(drawGraph).observe(network);
}
