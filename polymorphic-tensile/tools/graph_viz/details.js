function details(label, value) {
  const item = el("details");
  item.append(el("summary", label), el("pre", pretty(value)));
  return item;
}

function pair(label, value) {
  const item = el("div", null, "pair");
  item.append(el("span", label), el("span", value ?? "Not recorded"));
  return item;
}

function number(value, digits = 3) {
  return value == null ? "—" : Number(value).toFixed(digits);
}

function pct(value) {
  if (value == null || value === "") return "Abstain";
  const numeric = Number(value);
  const text = numeric && Math.abs(numeric) < .0005 ? numeric.toExponential(2) : number(numeric);
  return `${numeric > 0 ? "+" : ""}${text}%`;
}

function metric(label, value, missing = "Abstain") {
  const box = el("div", label, "metric");
  const absent = value == null || value === "";
  const score = el("strong", absent ? missing : pct(value), value < 0 ? "gain" : value > 0 ? "loss" : "");
  if (!absent) score.title = `${value}%`;
  box.append(score);
  return box;
}

function addCrosswalk(type, id) {
  const target = state.source === "core" ? "codex" : "core";
  const matches = crosswalk(type, id);
  if (!matches.length) return;
  const group = el("div", null, "row");
  group.append(el("span", target === "core" ? "V2 concepts" : "Codex δ concepts", "hint"));
  for (const key of matches) group.append(button(key + " ↗", () => {
    state.mode = "explore";
    switchGraph(target, type === "nodes" ? key : graphs[target].edges.get(key).source);
    if (type === "edges") inspectEdge(key);
  }, "link"));
  inspector.append(group);
  if (type === "edges" && (id === "steal" || matches.includes("steal"))) {
    inspector.append(el("p", "Concept only: the independent increment uses the queue, not StaticGrid.", "caution"));
  }
}

function nodeLinks(ids) {
  const links = el("div", null, "row");
  for (const id of new Set(ids)) {
    if (graph.nodes.has(id)) links.append(button(id, () => inspectNode(id), "link"));
  }
  return links;
}

function relatedPatterns(kind, id) {
  const related = catalogue().filter(item => patternInfo(item)[kind].includes(id));
  if (!related.length) return;
  const list = el("details");
  list.append(el("summary", `Related patterns · ${related.length}`));
  for (const item of related) list.append(button(patternInfo(item).title, () => showPattern(item.id), "item"));
  inspector.append(list);
}

function nodePanel(node) {
  const heading = el("div", node.kind.replaceAll("_", " ") + " · " + node.layer, "eyebrow");
  heading.prepend(icon(kind(node)));
  inspector.append(heading, el("h2", node.label));
  if (node.id !== node.label) inspector.append(el("code", node.id));
  if (node.meaning) inspector.append(el("p", node.meaning));
  if (node.packed) inspector.append(pair("Launch field", node.packed));
  if (node.expr || node.modes) inspector.append(el("pre", pretty(node.expr ?? node.modes)));
  if (node.subsystem) inspector.append(pair("Subsystem", node.subsystem));
  if (state.source === "core") {
    const options = matchingCases().filter(item => data.impacts[item.row.edit].roots.includes(node.id)
      && !item.row.control_mid && item.row.case !== "kernel_substitution");
    const choice = options.find(item => !item.flags.length && item.row.selection === "pinned" && item.row.edit === `remove_node(${node.id})`)
      ?? options.find(item => !item.flags.length && item.row.edit === `remove_node(${node.id})`)
      ?? options.find(item => !item.flags.length && data.impacts[item.row.edit].roots.length === 1) ?? options[0];
    if (choice) inspector.append(button(`Apply edit · ${options.length} matching cases →`, () => applyCase(choice), "cta"));
    else inspector.append(el("p", "No direct edit for this node in the selected regime.", "hint"));
    if (node.at) inspector.append(details("Source locations", node.at));
    if (Object.hasOwn(data.base.nodes, node.id)) inspector.append(details("Tuning parameter record", data.base.nodes[node.id]));
  } else {
    const records = data.codex.edits.filter(item => item.node_ids.includes(node.id));
    inspector.append(el("p", "Independent retrospective model · shown separately from graph-core."),
      details(`Mapped edits · ${records.length}`, records));
  }
  inspector.append(details("Node fields", node));
  addCrosswalk("nodes", node.id);
  relatedPatterns("nodes", node.id);
  const links = [...graph.edges.values()].filter(edge => visibleTypes.has(family(edge)) &&
    (node.id === edge.source || node.id === edge.target));
  inspector.append(el("h3", `Connections · ${links.length}`));
  for (const edge of links) {
    const adjacent = node.id === edge.source ? edge.target : edge.source;
    const arrow = edge.directed === false ? "—" : node.id === edge.source ? "→" : "←";
    const item = button(null, () => inspectEdge(edge.id), "item");
    item.title = edgeTip(edge);
    item.append(swatch(family(edge)), el("span", `${arrow} ${adjacent}`), el("span", edge.type, "hint"));
    inspector.append(item);
  }
}

function edgePanel(edge) {
  inspector.append(button("← Back to " + (state.mode === "explore" ? state.node : state.mode === "edit" ? "edit" : "pattern"),
    () => { state.edge = null; render(); }, "link"));
  const heading = el("h3", `${edge.type} · ${edge.layer}`, "row");
  heading.prepend(swatch(family(edge)));
  inspector.append(heading, el("h2", edge.id));
  const endpoints = el("div", null, "row");
  endpoints.append(button(edge.source, () => inspectNode(edge.source), "link"), el("span", edge.directed === false ? "—" : "→"),
    button(edge.target, () => inspectNode(edge.target), "link"));
  inspector.append(endpoints, pair("Confidence", confidence(edge)));
  if (edge.confidence_basis) inspector.append(pair("Confidence basis", edge.confidence_basis));
  if (edge.sign != null) inspector.append(pair("Component sign", edge.sign));
  if (magnitude(edge)) inspector.append(el("h3", "Magnitude"), el("pre", magnitude(edge)));
  if (magnitude(edge) === "unpriced") {
    inspector.append(el("p", "No stand-alone magnitude on this edge. Graph-core may still price a whole edit through its mechanism paths.", "hint"));
  }
  if (edge.admissible === false) inspector.append(el("p", "Baseline only · not admissible", "caution"));
  if (edge.regime) inspector.append(el("h3", "Regime"), el("pre", pretty(edge.regime)));
  if (edge.duty) inspector.append(pair("Duty", edge.duty));
  if (edge.cost) inspector.append(el("p", pretty(edge.cost)));
  inspector.append(el("h3", "Provenance"), el("pre", pretty(evidenceOf(edge))), details("All edge fields", edge));
  addCrosswalk("edges", edge.id);
  relatedPatterns("edges", edge.id);
}

function heldOut(item) {
  const row = item.row;
  const forecast = data.held[row.mid];
  if (!forecast || item.abstain) {
    inspector.append(el("p", item.abstain ? "No complete price to score." : "No matched held-out forecast."));
    return;
  }
  inspector.append(el("p", forecast.fold, "tag"));
  if (!forecast.matched) {
    inspector.append(el("p", `Priced grid ${forecast.priced_grid} ≠ launched grid ${forecast.launched_grid}. No matched score.`, "caution"));
    return;
  }
  const stat = data.folds[forecast.fold].anchored;
  const increment = row.case === "work_stealing" && row.base_edit;
  if (increment) inspector.append(el("p", "Historical anchor: incumbent A, not the measured queue Q used above. Errors belong to the historical predictions only.", "caution"));
  else inspector.append(el("p", "Historical estimates, separate from the current graph replay.", "hint"));
  for (const arm of ["anchored", "structure"]) {
    const err = forecast[arm + "_error_pp"];
    const shown = err == null ? "Abstain" : `${pct(forecast[arm])} · ${number(err)} pp error`;
    inspector.append(pair(arm === "anchored" ? "Anchored" : "Structure only", shown));
  }
  inspector.append(el("p", `Anchored fold · ${stat.n} rows · Spearman ${number(stat.spearman)} · median |log error| ${number(stat.med_abs_log, 4)}`, "hint"));
  if (stat.within_one_floor != null) {
    const floor = forecast.fold.startsWith("P3:") ? "verdict floor (not guard floor)" : "measured floor";
    inspector.append(el("p", `Within one ${floor}: ${number(stat.within_one_floor * 100, 1)}% of ${stat.n_floor ?? stat.n} rows`, "hint"));
  }
  inspector.append(details("Historical record and control", forecast));
}

function recoveryMenu(menu) {
  if (!menu) {
    inspector.append(el("p", "Withheld: no actionable price or no qualified comparison."));
    return;
  }
  inspector.append(el("p", "Ranked by predicted time. Savings vs trigger: positive is faster. Assumes workspace and prepacked weights are available."));
  if (menu.infeasible) inspector.append(el("p", menu.infeasible_reason, "caution"));
  for (const [index, entry] of menu.ranked.entries()) {
    const group = el("div", null, "group");
    const replacement = graph.edges.get(entry.edge)?.proposal?.replaces_trigger;
    group.append(el("strong", `${index + 1}. ${entry.edit}`));
    if (entry.edge) group.append(el("p", replacement ? "Replaces trigger" : "After trigger", "hint"));
    group.append(pair("Time vs base", pct(entry.pred_delta_vs_base_pct)), pair("Saving vs trigger", pct(entry.recovery_ratio_pct)));
    if (entry.edge) group.append(button(entry.edge, () => inspectEdge(entry.edge), "link"));
    if (entry.costs) group.append(el("p", pretty(entry.costs)));
    inspector.append(group);
  }
  if (menu.excluded.length || menu.ineligible.length) inspector.append(details("Excluded actions and reasons", [...menu.excluded, ...menu.ineligible]));
  inspector.append(el("h3", `Pattern lookup · ${menu.patterns.length}`));
  if (!menu.patterns.length) {
    inspector.append(el("p", "No matching trigger and axis. A duty substitution need not match a pattern’s literal trigger."));
    return;
  }
  inspector.append(el("p", "Structural proposals only. No noise threshold or proof that a host patch fires. Same-problem measurements may use a different action or pin."));
  for (const offer of menu.patterns) {
    const group = el("div", null, "group");
    group.append(el("span", offer.proposable ? "Proposed check" : "Not proposed", "tag"),
      el("strong", offer.compensation));
    if (offer.unpriced) group.append(el("p", "Abstain · unpriced pattern"));
    else group.append(pair("Time vs base", pct(offer.pred_delta_vs_base_pct)), pair("Saving vs trigger", pct(offer.pred_recovery_ratio_pct)));
    group.append(pair("Guard · shape only", offer.handoff_guard_shape_match ?? "No guard"),
      pair("Same problem", `${offer.measured_support.length} records`));
    if (offer.same_final_action_as) group.append(el("p", `Same result as ${offer.same_final_action_as}`));
    group.append(details("Checks and unverified clauses", offer), button(offer.pattern + " →", () => showPattern(offer.pattern), "link"));
    inspector.append(group);
  }
}

function edgeLinks(ids) {
  const links = el("div", null, "row");
  for (const id of new Set(ids)) {
    links.append(graph.edges.has(id) ? button(id, () => inspectEdge(id), "link") : el("code", id));
  }
  return links;
}

function priceCoverage(structured) {
  const box = el("div", null, "group");
  box.append(el("span", "Price coverage", "eyebrow"), el("strong",
    structured.unpriced ? "Unpriced · no reached mechanism carries a price"
      : structured.partial ? "Partial · the sum omits a reached mechanism"
        : "Complete · every reached mechanism is priced"));
  for (const node of structured.unpriced_nodes) {
    box.append(el("p", `${node.feature} → ${node.node} has no price: ${node.reason}`, "caution"), edgeLinks(node.edge_ids));
  }
  for (const term of structured.priced_terms) {
    box.append(pair(term.mechanism, `Δlog ${number(term.dlog, 4)}`), edgeLinks(term.edge_ids));
  }
  const all = el("details");
  all.append(el("summary", `Mechanism edges · ${structured.mechanism_edge_ids.length}`), edgeLinks(structured.mechanism_edge_ids));
  box.append(all);
  return box;
}

function editPanel(item) {
  if (!item) {
    inspector.append(el("h2", "No matching cases"), el("p", "Change the regime filters to select a recorded cell."));
    return;
  }
  const {row, base, prediction, abstain, flags} = item;
  const effect = data.impacts[row.edit];
  const queue = base.TPS === "SK" && base.WA === "queue";
  inspector.dataset.mid = row.mid;
  const title = commonActions.get(row.edit) ?? effect.roots.join(" + ");
  inspector.append(el("div", `${opNames[effect.op]} · ${row.edit_id}`, "eyebrow"),
    el("h2", title), el("pre", row.edit),
    el("p", caseName(row)), el("p", `Base: ${row.base_edit || "Incumbent"} · ${row.selection} ${row.solution || "(no pin)"}`, "hint"));
  for (const warning of flags) inspector.append(el("p", warning, "caution"));
  if (row.control_mid) inspector.append(el("p", row.note, "caution"));
  const metrics = el("div", null, "metric-row");
  metrics.append(metric(queue ? "Predicted vs Q" : "Predicted vs base", abstain ? null : prediction.delta_pct),
    metric(queue ? "Measured vs Q" : "Measured vs base", row.meas_pct, "None"));
  inspector.append(metrics, el("p", "Latency change · negative is faster", "hint"));
  if (abstain) inspector.append(el("p", abstain, "caution"));
  inspector.append(priceCoverage(prediction.structured));
  inspector.append(el("p", `Current graph · full-fit constants · ${base.base_us ? `anchored on ${queue ? "queue Q" : "base"} (${base.base_us} µs)` : "no measured time anchor"}`, "hint"));
  if (row.noise_pct) inspector.append(el("p", `Noise ${row.noise_pct}% · ${row.noise_kind}`, "hint"));
  inspector.append(el("p", `Grid occupancy ${number(item.occupancy, 2)} WG/CU · batch ${row.batch}`, "hint"),
    details("Ledger and control · " + row.mid, row));
  const menu = item.menus[state.requirement];
  const first = menu?.ranked[0];
  const navigation = el("div", null, "row");
  const closure = el("h3", "Forced closure");
  const accuracy = el("h3", "Held-out accuracy");
  const recovery = el("h3", "Compensating changes");
  for (const [label, section] of [["Closure", closure], ["Accuracy", accuracy], ["Recovery", recovery]]) {
    navigation.append(button(label, () => section.scrollIntoView({block: "start"})));
  }
  inspector.append(navigation);
  if (first) {
    const preview = el("div", null, "group");
    preview.append(el("span", "Top structural check", "eyebrow"), el("strong", first.edit));
    if (first.edge) preview.append(pair("Saving vs trigger", pct(first.recovery_ratio_pct)));
    preview.append(el("p", "Model rank, not a verified win.", "hint"));
    inspector.append(preview);
  }
  inspector.append(closure);
  for (const [step, values] of prediction.closure) {
    const box = el("div", null, "group");
    if (graph.edges.has(step)) box.append(button(step, () => inspectEdge(step), "link"));
    else box.append(el("code", step));
    if (Object.keys(values).length) box.append(el("p", Object.entries(values).map(([key, value]) => `${key} = ${value}`).join(" · ")));
    inspector.append(box);
  }
  inspector.append(nodeLinks(effect.roots), el("p", `${effect.reach.length} structurally reachable nodes. Reach includes potential constraints, derivations and clamps, not just fired rules.`, "hint"));
  const reach = el("details");
  reach.append(el("summary", "Explore possible reach"), nodeLinks(effect.reach));
  inspector.append(reach, details("Python paths · log contributions", prediction.paths),
    details("Graph inputs and raw result", {base, base_closure: item.base_closure, constants: data.constants, prediction}));
  inspector.append(accuracy);
  heldOut(item);
  inspector.append(recovery);
  recoveryMenu(menu);
  inspector.append(el("h3", row.control_mid ? "Control source" : "Measurement source"), el("p", row.source));
}

function measuredGroups(pattern) {
  inspector.append(el("h3", "Measured recovery"));
  if (pattern.qualification) {
    const panel = pattern.qualification;
    const box = el("div", null, "group");
    box.append(el("strong", "Qualification · separate from lookup"), el("p", panel.result),
      el("p", "Fixed panel · not filtered or used to rank proposals.", "hint"),
      details("Measurements and controls", panel.measurements), pair("Evidence commit", panel.source_commit));
    for (const source of panel.sources) box.append(el("p", source, "hint"));
    if (pattern.verification) box.append(el("strong", "Clean-stack recheck"),
      el("p", pattern.verification.result), el("p", pattern.verification.source, "hint"));
    inspector.append(box);
  }
  if (!pattern.measured_recovery?.length) {
    if (!pattern.qualification) inspector.append(el("p", "No measured recovery recorded."));
    return;
  }
  inspector.append(el("p", "Ledger time vs trigger · negative is faster. Stored medians cover all rows; filters narrow the pairs below."));
  for (const group of pattern.measured_recovery ?? []) {
    const box = el("div", null, "group");
    if (!group.n) {
      box.append(el("strong", group.label), el("p", "No same-source ledger pairs for this contrast.", "hint"));
      inspector.append(box);
      continue;
    }
    const pairs = (group.pairs ?? []).filter(item => matches(byMid.get(item.compensation_mid)));
    box.append(el("strong", group.label), pair(`All ${group.n} · median`, group.median_recovery_vs_trigger_pct == null ? "Not recorded" : pct(group.median_recovery_vs_trigger_pct)));
    if (group.range_pct) box.append(pair("Range", group.range_pct.map(pct).join(" to ")));
    box.append(el("p", `${pairs.length} matching pairs · inspect actual actions and controls.`, "hint"));
    for (const item of pairs) {
      const trigger = byMid.get(item.trigger_mid), comp = byMid.get(item.compensation_mid);
      const entry = el("details");
      entry.append(el("summary", `${item.shape} · N=${comp.row.N} · ${dtypeLabel(comp.row)} · ${pct(item.recovery_vs_trigger_pct)}`),
        el("p", item.recovery_basis), el("p", `Trigger: ${trigger?.row.edit ?? "Incumbent"}`),
        el("p", `Compensation: ${comp.row.edit}`));
      for (const warning of new Set([...(trigger?.flags ?? []), ...comp.flags])) entry.append(el("p", warning, "caution"));
      const links = el("div", null, "row");
      if (trigger) links.append(button(`Trigger · ${trigger.row.mid}`, () => applyCase(trigger), "link"));
      links.append(button(`Result · ${comp.row.mid}`, () => applyCase(comp), "link"));
      entry.append(links, details("Pair evidence", item));
      box.append(entry);
    }
    inspector.append(box);
  }
}

function patternPanel(pattern) {
  const info = patternInfo(pattern);
  inspector.append(el("div", state.source === "codex" ? "Codex δ · retrospective" : pattern.schema === nativeSchema ? "Graph-core pattern" : "Catalogue only", "eyebrow"),
    el("h2", info.title), el("p", pattern.id, "hint"));
  if (state.source === "codex") {
    inspector.append(el("p", "Independent historical medians vs fallback, not a live proposal. Negative is faster.", "caution"),
      pair("Regime", pattern.regime_filter), pair("Matched cells", pattern.n),
      pair("Historical prediction", pct(pattern.predicted_vs_fallback_pct)),
      pair("Measured", pattern.measured_vs_fallback_pct == null ? "None" : pct(pattern.measured_vs_fallback_pct)),
      pair("Paired vs clamp", pattern.paired_vs_clamp_pct == null ? "None" : pct(pattern.paired_vs_clamp_pct)),
      el("h3", "Costs"), el("pre", pretty(pattern.costs)), details("Independent edit and keys", info.edit));
  } else if (pattern.schema !== nativeSchema) {
    inspector.append(el("p", "Foreign pattern schema · catalogue only. Graph-core does not price this record.", "caution"));
    if (pattern.native_pattern) inspector.append(button(`Open ${pattern.native_pattern} →`, () => showPattern(pattern.native_pattern), "link"));
    if (pattern.source_commit) inspector.append(pair("Evidence commit", pattern.source_commit));
    if (pattern.status) inspector.append(el("p", pattern.status));
    for (const key of ["rule", "trigger", "compensation", "measured_recovery", "costs", "handoff_guard", "handoff", "limits", "invalid_transfer"]) {
      if (pattern[key] != null) inspector.append(el("h3", key.replaceAll("_", " ")), el("pre", pretty(pattern[key])));
    }
  } else {
    if (pattern.admissible === false) inspector.append(el("p", "Historical baseline only · not an admissible edit.", "caution"));
    if (pattern.unpriced) inspector.append(el("p", "Abstain · unpriced pattern", "caution"));
    const trigger = pattern.trigger.edit ?? pattern.trigger.event;
    const comp = pattern.compensation.edit ?? pattern.compensation.rule;
    inspector.append(el("pre", `${trigger || "Incumbent"}\n→ ${comp}`),
      pair("Requirement", pattern.requirement.join(", ")), pair("Contracts", pattern.needs.join(", ") || "None"));
    if (pattern.trigger.condition) inspector.append(el("p", pattern.trigger.condition));
    for (const limit of pattern.limits ?? []) inspector.append(el("p", limit, "caution"));
    const option = matchingCases().find(item => Object.values(item.menus).some(menu => menu.patterns.some(entry => entry.pattern === pattern.id)));
    if (option && !pattern.unpriced) inspector.append(button("Replay matching trigger →", () => {
      state.requirement = Object.keys(option.menus).find(key => option.menus[key].patterns.some(entry => entry.pattern === pattern.id));
      applyCase(option);
    }, "cta"));
    measuredGroups(pattern);
    inspector.append(el("h3", "Costs"), el("pre", pretty(pattern.costs)),
      el("h3", "Handoff and guards"), el("p", pattern.handoff.status));
    for (const path of pattern.handoff.note ?? []) inspector.append(el("p", path, "hint"));
    for (const branch of pattern.handoff.patch_series ?? []) inspector.append(el("p", branch));
    if (pattern.handoff.commits.length) inspector.append(pair("Product commits", pattern.handoff.commits.join(" → ")));
    if (pattern.handoff_guard) inspector.append(el("pre", pretty(pattern.handoff_guard)));
    inspector.append(details("Handoff status and limitations", pattern.handoff), details("Expected recovery", pattern.expected_recovery));
    if (pattern.applicability) inspector.append(details("Applicability", pattern.applicability));
  }
  if (info.nodes.length) inspector.append(el("h3", "Linked nodes"), nodeLinks(info.nodes));
  for (const id of new Set(info.edges)) inspector.append(button(id, () => inspectEdge(id), "item"));
  inspector.append(details("Pattern record", pattern));
}
