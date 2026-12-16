const data = JSON.parse(byId("graph-data").textContent);
const nativeSchema = "polymorphic-tensile/graph-v2-pattern/1";
const pretty = value => typeof value === "string" ? value : JSON.stringify(value, null, 2);
const controller = byId("controls");
const inspector = byId("inspector");
const visibleTypes = new Set(Object.keys(families));
const byMid = new Map(data.cases.map(item => [item.row.mid, item]));
const state = {
  mode: "explore", source: "core", node: "StaggerU", edge: null, page: 0, all: false, links: false,
  pattern: "graph-core-uso1-col-rewire", mid: null, requirement: "both", filters: {}, showFilters: false,
};

function el(tag, text, style) {
  const item = document.createElement(tag);
  if (text != null) item.textContent = text;
  if (style) item.className = style;
  return item;
}

function button(label, action, style) {
  const item = el("button", label, style);
  item.onclick = action;
  return item;
}

function selector(id, label, options, selected, change, style) {
  const field = el("label", label, style);
  const select = el("select");
  select.id = id;
  for (const [key, text] of options) select.add(new Option(text, key));
  select.value = selected;
  select.title = select.selectedOptions[0]?.text ?? "";
  select.onchange = () => change(select.value);
  field.append(select);
  return field;
}

function makeGraph(source, layer, base) {
  const nodes = new Map(), edges = new Map();
  if (base) {
    for (const node of Object.values(base.nodes)) nodes.set(node.id, {id: node.id, kind: node.kind,
      label: node.id, subsystem: node.subsystem, layer: "v1"});
  }
  for (const node of source.nodes) nodes.set(node.id, {...nodes.get(node.id), ...node, layer});
  for (const edge of source.edges) edges.set(edge.id, {...edge, layer});
  for (const edge of base?.edges ?? []) {
    edges.set(edge.id, {...edge, source: edge.src, target: edge.dst, type: edge.kind, layer: "v1"});
  }
  return {nodes, edges};
}

const graphs = {
  core: makeGraph(data.graph, "v2", data.base),
  codex: makeGraph(data.codex, data.codex.schema_version),
};
let graph = graphs.core;

const dtypeLabel = row => row.dtypeB && row.dtypeB !== row.dtype ? `${row.dtype}/${row.dtypeB}` : row.dtype;
const regime = [
  ["arch", "Arch", item => item.row.arch],
  ["dtype", "Dtype", item => dtypeLabel(item.row)],
  ["occupancy", "Occupancy", item => item.occupancy < 1 ? "< 1" : item.occupancy < 4 ? "1 – <4" : item.occupancy < 16 ? "4 – <16" : "≥ 16"],
  ["depth", "K depth", item => item.row.K],
  ["tokens", "Tokens · N", item => item.row.N],
  ["batch", "Batch", item => item.row.batch],
  ["band", "Regime", item => item.row.rho_band],
];

function matches(item) {
  return regime.every(([key, , read]) => !state.filters[key] || read(item) === state.filters[key]);
}

function matchingCases() {
  return data.cases.filter(matches);
}

function filters() {
  const panel = byId("filters");
  const count = Object.values(state.filters).filter(Boolean).length;
  byId("filter-toggle").hidden = state.source !== "core";
  byId("filter-toggle").setAttribute("aria-expanded", state.showFilters);
  byId("regime-label").textContent = count ? `Regime · ${count}` : "Regime";
  byId("filter-toggle").classList.toggle("active", count > 0);
  panel.hidden = !state.showFilters || state.source !== "core";
  panel.replaceChildren();
  if (panel.hidden) return;
  for (const [key, label, read] of regime) {
    const values = [...new Set(data.cases.map(read))].sort((first, second) =>
      first.localeCompare(second, "en", {numeric: true}));
    const field = selector("filter-" + key, label, [["", "All"], ...values.map(value => [value, value])],
      state.filters[key] || "", value => {
        state.filters[key] = value;
        if (state.mode === "edit") {
          const available = matchingCases();
          const current = byMid.get(state.mid);
          const next = available.find(item => item === current) ?? available.find(item => item.row.edit === current?.row.edit) ?? available[0];
          selectCase(next);
        }
        render();
      });
    if (key === "occupancy") field.title = "Grid occupancy: workgroups per compute unit, not resident waves";
    panel.append(field);
  }
  panel.append(button("Reset", resetFilters));
}

function resetFilters() {
  state.filters = {};
  if (state.mode === "edit" && !state.mid) selectCase(defaultCase());
  render();
}

function focusOn(id) {
  if (graph.nodes.has(id)) state.node = id;
  state.edge = null;
  state.page = 0;
  state.all = false;
  state.links = false;
}

function inspectNode(id, explore = false) {
  if (explore) state.mode = "explore";
  focusOn(id);
  render();
}

function inspectEdge(id) {
  const edge = graph.edges.get(id);
  visibleTypes.add(family(edge));
  if (edge.source !== state.node && edge.target !== state.node) state.node = edge.source;
  state.edge = id;
  state.page = 0;
  state.all = false;
  state.links = false;
  render();
}

function switchGraph(source, id) {
  const target = id ?? crosswalk("nodes", state.node)[0] ?? "StaggerU";
  state.source = source;
  graph = graphs[source];
  state.pattern = source === "core" ? "graph-core-uso1-col-rewire" : data.codex.patterns[0].id;
  if (state.mode === "edit") state.mode = "explore";
  focusOn(target);
  if (state.mode === "patterns") showPattern(state.pattern);
  else render();
}

function crosswalk(type, id) {
  const table = data.crosswalk[type];
  if (state.source === "codex") return Object.hasOwn(table, id) ? [table[id]].flat() : [];
  return Object.keys(table).filter(key => [table[key]].flat().includes(id));
}

const opNames = {remove_node: "Remove node", add_node: "Add node", rewire_edge: "Rewire edge", set: "Set value"};
const opFor = item => data.impacts[item.row.edit].op;
const caseName = row => `${row.arch} · ${dtypeLabel(row)} · ${row.M}×${row.N}×${row.K} · ${row.mid}`;
const commonActions = new Map([
  ["add_node(USO,mode=1)", "USO · both axes"],
  ["add_node(USO,mode=2)", "USO · column mode"],
  ["add_node(WorkQueueStealing)", "Work stealing · queue control"],
  ["add_node(StreamK)", "Stream-K · host grid"],
  ["remove_node(StreamK)", "Stream-K · refusal example"],
]);

function defaultCase() {
  const available = matchingCases();
  const removals = available.filter(item => item.row.edit === "remove_node(StaggerU)" && !item.flags.length);
  return removals.find(item => item.row.selection === "pinned") ?? removals[0] ?? available[0];
}

function selectCase(item) {
  state.mid = item?.row.mid ?? null;
  focusOn(item ? data.impacts[item.row.edit].roots[0] : "StaggerU");
  if (!item) return;
  if (!Object.hasOwn(item.menus, state.requirement)) state.requirement = Object.keys(item.menus)[0] ?? "both";
}

function applyCase(item) {
  if (state.source !== "core") state.pattern = "graph-core-uso1-col-rewire";
  state.source = "core";
  graph = graphs.core;
  state.mode = "edit";
  if (item && !matches(item)) state.filters = {};
  selectCase(item);
  render();
}

function editControls() {
  const current = byMid.get(state.mid);
  const available = matchingCases();
  if (!current) {
    controller.append(el("span", "No replays match these filters.", "empty"), button("Clear filters", resetFilters));
    return;
  }
  const choices = Object.entries(opNames).filter(([key]) => available.some(item => opFor(item) === key));
  const sameOp = available.filter(item => opFor(item) === opFor(current));
  const actions = [...new Set(sameOp.map(item => item.row.edit))];
  actions.sort((first, second) => Number(commonActions.has(second)) - Number(commonActions.has(first)));
  const cells = sameOp.filter(item => item.row.edit === current.row.edit);
  controller.append(
    selector("operation", "Operation", choices, opFor(current), value => applyCase(available.find(item => opFor(item) === value))),
    selector("action", "Action", actions.map(edit => [edit, edit.includes("KernelSubstitution") ? `Baseline only · ${edit}` : commonActions.get(edit) ?? edit]),
      current.row.edit, value => applyCase(sameOp.find(item => item.row.edit === value)), "wide"),
    selector("cell", `Case · ${cells.length}`, cells.map(item => [item.row.mid, caseName(item.row)]),
      state.mid, value => applyCase(byMid.get(value)), "wide"),
  );
  const axes = Object.keys(current.menus);
  if (axes.length) controller.append(selector("requirement", "Require", axes.map(key => [key, {col: "Column", row: "Row", both: "Both axes", none: "None"}[key]]),
    state.requirement, key => { state.requirement = key; render(); }));
}

function catalogue() {
  return state.source === "codex" ? data.codex.patterns : data.patterns;
}

function patternInfo(pattern) {
  if (state.source === "codex") {
    const edit = data.codex.edits.find(item => item.id === pattern.compensation_edit_id);
    return {title: `${pattern.baseline} → ${edit.edit}`, nodes: pattern.node_ids, edges: pattern.edge_ids,
      edit, first: graph.edges.get(pattern.trigger_edge_id).target};
  }
  return {title: pattern.label ?? pattern.id,
    nodes: [pattern.trigger, pattern.compensation].flatMap(item => item?.node_ids ?? []),
    edges: [pattern.trigger, pattern.compensation].flatMap(item => item?.edge_ids ?? []),
    first: pattern.trigger?.node_ids?.[0]};
}

function showPattern(id) {
  state.pattern = id;
  state.mode = "patterns";
  const item = catalogue().find(pattern => pattern.id === id);
  const info = patternInfo(item);
  focusOn(info.first);
  state.links = info.edges.length > 0;
  render();
}

function patternControls() {
  const options = catalogue().map(pattern => {
    const archive = state.source === "core" && pattern.schema !== nativeSchema;
    return [pattern.id, (archive ? "Catalogue · " : "") + patternInfo(pattern).title];
  });
  controller.append(selector("pattern", `Recovery pattern · ${options.length}`, options, state.pattern, showPattern, "wide"));
  for (const [arrow, offset] of [["‹", -1], ["›", 1]]) {
    const index = options.findIndex(([id]) => id === state.pattern);
    const item = button(arrow, () => showPattern(options[(index + options.length + offset) % options.length][0]));
    item.setAttribute("aria-label", offset < 0 ? "Previous pattern" : "Next pattern");
    controller.append(item);
  }
}

function currentImpact() {
  const effect = {nodes: new Set(), edges: new Set(), forced: new Set(), direct: new Set(), roots: new Set(), caption: ""};
  const current = byMid.get(state.mid);
  if (state.mode === "edit" && current) {
    const impact = data.impacts[current.row.edit];
    effect.nodes = new Set(impact.reach);
    effect.roots = new Set(impact.roots);
    for (const entry of current.menus[state.requirement]?.ranked ?? []) {
      if (entry.edge) effect.edges.add(entry.edge);
    }
    for (const [id] of current.prediction.closure) {
      const edge = graph.edges.get(id);
      if (!edge) continue;
      effect.forced.add(id);
      effect.nodes.add(edge.target);
    }
    for (const edge of graph.edges.values()) {
      if (["constraint", "derivation", "clamp"].includes(edge.type) && effect.nodes.has(edge.source)) {
        effect.edges.add(edge.id);
        if (effect.roots.has(edge.source)) effect.direct.add(edge.id);
      }
    }
    effect.caption = `${impact.reach.length} nodes in possible reach · ${effect.forced.size} forced edge${effect.forced.size === 1 ? "" : "s"} in bold`;
  } else if (state.mode === "patterns") {
    const info = patternInfo(catalogue().find(item => item.id === state.pattern));
    effect.nodes = new Set(info.nodes);
    effect.direct = effect.edges = new Set(info.edges);
    effect.caption = info.edges.length ? `${effect.edges.size} declared links · not a timing trace` : "No declared links · background graph only";
  } else {
    effect.caption = state.source === "codex" ? "Independent projection · concept links only" :
      state.all ? "Grouped by kind or tuning subsystem · select a node to focus" : "Select a node to explore · hover an edge for evidence";
  }
  return effect;
}

function render() {
  tooltip.hidden = true;
  byId("results").hidden = true;
  byId("source").value = state.source;
  byId("counts").textContent = `${graph.nodes.size} nodes · ${graph.edges.size.toLocaleString()} edges`;
  if (state.source === "core" && Object.values(state.filters).some(Boolean)) {
    byId("counts").textContent += ` · ${matchingCases().length} replays`;
  }
  for (const item of document.querySelectorAll("nav button")) item.setAttribute("aria-pressed", item.dataset.mode === state.mode);
  byId("all").setAttribute("aria-pressed", state.all);
  byId("links").hidden = state.mode !== "patterns" || !currentImpact().edges.size;
  byId("links").setAttribute("aria-pressed", state.links);
  byId("focus").setAttribute("aria-pressed", !state.all && !state.links);
  filters();
  controller.replaceChildren();
  controller.hidden = state.mode === "explore";
  if (state.mode === "edit") editControls();
  if (state.mode === "patterns") patternControls();
  drawLegend();
  drawGraph();
  inspector.replaceChildren();
  delete inspector.dataset.mid;
  if (state.edge) edgePanel(graph.edges.get(state.edge));
  else if (state.mode === "edit") editPanel(byMid.get(state.mid));
  else if (state.mode === "patterns") patternPanel(catalogue().find(item => item.id === state.pattern));
  else nodePanel(graph.nodes.get(state.node));
  inspector.scrollTop = 0;
}

function searchEvents() {
  const field = byId("search"), results = byId("results");
  let index = 0;
  function search() {
    const query = field.value.trim().toLowerCase();
    const hits = [];
    function match(id, type, action) {
      const key = id.toLowerCase();
      if (key.includes(query)) hits.push({id, type, action, score: key === query ? 0 : key.startsWith(query) ? 1 : 2});
    }
    for (const node of graph.nodes.values()) match(node.id, node.kind, () => inspectNode(node.id, true));
    for (const edge of graph.edges.values()) match(edge.id, edge.type, () => { state.mode = "explore"; inspectEdge(edge.id); });
    if (state.source === "core" && query) {
      for (const item of data.cases) match(item.row.mid, item.row.edit_id, () => applyCase(item));
    }
    results.replaceChildren();
    index = 0;
    for (const hit of hits.sort((first, second) => first.score - second.score).slice(0, 30)) {
      const choice = button(hit.id, () => { field.value = ""; field.blur(); hit.action(); });
      choice.append(el("div", hit.type, "hint"));
      results.append(choice);
    }
    if (hits.length) results.firstChild.className = "current";
    else results.append(el("p", "No matching IDs in this graph."));
    results.hidden = false;
    results.scrollTop = 0;
  }
  field.oninput = field.onfocus = search;
  field.onkeydown = event => {
    const choices = results.querySelectorAll("button");
    if (event.key === "Escape") { results.hidden = true; field.blur(); }
    if (results.hidden || !choices.length) return;
    if (event.key === "Enter") choices[index].click();
    if (!["ArrowDown", "ArrowUp"].includes(event.key)) return;
    event.preventDefault();
    choices[index].className = "";
    index = (index + choices.length + (event.key === "ArrowDown" ? 1 : -1)) % choices.length;
    choices[index].className = "current";
    choices[index].scrollIntoView({block: "nearest"});
  };
  document.addEventListener("keydown", event => {
    if (event.key === "/" && document.activeElement !== field && !byId("guide").open) {
      event.preventDefault();
      field.focus();
    }
    if (event.key === "Escape") { results.hidden = true; tooltip.hidden = true; }
  });
  document.addEventListener("pointerdown", event => { if (!event.target.closest(".search")) results.hidden = true; });
}

for (const tab of document.querySelectorAll("nav button")) {
  tab.onclick = () => {
    if (tab.dataset.mode === "edit") applyCase(byMid.get(state.mid) && matches(byMid.get(state.mid)) ? byMid.get(state.mid) : defaultCase());
    else if (tab.dataset.mode === "patterns") showPattern(state.pattern);
    else { state.mode = "explore"; state.links = false; state.edge = null; render(); }
  };
}
byId("source").onchange = event => switchGraph(event.target.value);
byId("filter-toggle").onclick = () => { state.showFilters = !state.showFilters; render(); };
byId("help").onclick = () => byId("guide").showModal();
byId("close").onclick = () => byId("guide").close();
byId("hashes").append(details("Snapshot · SHA-256", {"tools/graph_core.py": data.evaluator, ...data.sha256}));
diagramEvents();
searchEvents();
render();
