"""Usage: tools/origami_eval.py propose --case ID --method all [--available WORKSPACE]. No search."""

import graph_core as core
from graph_origami import bridge
from graph_origami.evidence import require


SCHEMA = 'polymorphic-tensile/graph-origami-menu/1'


def action(cell):
    pitch = cell.get('panel_pitch', 256) if cell.get('layoutA') == 'PanelPitchA' else None
    resolved = dict(cell)
    if cell.get('TPS') == 'SK':
        if cell.get('WA') == 'queue':
            resolved.setdefault('sk_parts', cell.get('queue_parts'))
            resolved.setdefault('sk_grid', cell.get('queue_grid'))
        else:
            resolved.setdefault('sk_grid', cell.get('planned_grid'))
    return (*core.final_action(resolved), cell.get('WGM'), cell.get('GA'), pitch)


def match(pattern, ops, reference, requirement):
    if pattern.get('kind') == 'correctness' or pattern['trigger'].get('edit') is None:
        return None
    if not core._match_trigger(core.parse_edit(pattern['trigger']['edit']), ops):
        return None
    required = pattern.get('requirement', ['both'])
    if 'any' not in required and requirement not in required:
        return None
    require(pattern.get('admissible', True) and not pattern.get('unpriced'), 'catalogue only; not priced')
    failures = core.check_predicates(pattern.get('applicability'), reference)
    require(not failures, '; '.join(failures))
    guard = pattern.get('handoff_guard')
    status = None
    if guard:
        failed, unknown = core.check_guard(guard.get('predicates'), reference)
        status = dict(failed=failed, unknown=unknown, unverified=guard.get('unverified', []),
                      shape_only=True, edit=guard.get('edit'))
    return dict(pattern=pattern['id'], guard=status, needs=pattern.get('needs', []))


def menu(reference, trigger, trig_cell, graph, requirement):
    """Take only the fixed graph and catalogue proposals. No measurements participate."""
    ops = core.parse_edit(trigger)
    candidates, skipped = core.candidate_compensations(reference, ops, graph, requirement, trig_cell,
                                                        with_reasons=True)
    excluded = [dict(source=key, compensation=text, reasons=[reason]) for key, text, reason in skipped]
    offers = {}
    for edge, text, replaces in candidates:
        proposal = edge['proposal']
        if not edge.get('admissible', True) or proposal.get('unpriced') or 'KernelSubstitution' in text:
            excluded.append(dict(source=edge['id'], compensation=text, reasons=['inadmissible substitution']))
            continue
        offers[text, replaces] = dict(edges=[edge['id']], patterns=[], needs=proposal.get('needs', []))
    for pattern in core.load_patterns():
        try:
            result = match(pattern, ops, reference, requirement)
            if result is None:
                continue
            compensation = pattern['compensation']
            replaces = bool(compensation.get('replaces_trigger'))
            for text in core._variants(compensation, reference):
                require('KernelSubstitution' not in text, 'kernel substitution forbidden')
                edges = [key for key in compensation.get('edge_ids', []) if key.startswith('sub:')]
                if edges and (text, replaces) not in offers and ops:
                    excluded.append(dict(source=pattern['id'], compensation=text,
                                         reasons=['substitution edge did not pass structural prefilter']))
                    continue
                offer = offers.setdefault((text, replaces), dict(edges=edges, patterns=[], needs=[]))
                offer['patterns'].append(result)
                offer['needs'] = sorted(set(offer['needs']) | set(result['needs']))
        except ValueError as error:
            excluded.append(dict(source=pattern['id'], reasons=[str(error)]))
    return offers, excluded


def propose(trigger, incumbent, regime, *, method='stock', base_edit='', requirement='both', available=(), graph=None):
    """Lookup and rank fixed, admissible same-incumbent templates. No runtime enablement."""
    graph = bridge.fixed_graph(graph)
    require(set(available) <= bridge.CONTRACTS, 'unknown contract')
    require(requirement in ('none', 'row', 'col', 'both'), 'unknown equivalence requirement')
    initial = bridge.predict(trigger, incumbent, regime, base_edit=base_edit, method=method, graph=graph)
    before, kept = initial['reference'], initial['edited']
    offers, excluded = menu(before, trigger, kept, graph, requirement)
    actions = {action(kept): 'keep'}
    baseline = initial['weight']['after']
    prices = [initial]
    choices = []
    keep_ok = core.requirement_ok(kept, requirement) and set(initial['needs']) <= set(available)
    for (text, replaces), offer in offers.items():
        edit = text if replaces or not trigger else trigger + ';' + text
        item = dict(offer, compensation=text, edit=edit, replaces_trigger=replaces)
        try:
            require(set(item['needs']) <= set(available), 'missing contract: ' +
                    ','.join(sorted(set(item['needs']) - set(available))))
            context = regime
            if 'PREPACKED_WEIGHTS' in item['needs']:
                context = dict(regime, prepacked=True)
            base, target, base_trace, target_trace = bridge.closed(edit, incumbent, context, base_edit, method, graph)
            require(not kept.get('uso') or target.get('uso'), 'cannot discard USO policy')
            require(core.requirement_ok(target, requirement), 'fails requested equivalence')
            require(set(bridge.contracts(target, graph)) <= set(available), 'missing final configuration contract')
            identity = action(target)
            require(identity not in actions, f'duplicate final action: {actions.get(identity)}')
            require(action(base) == action(before), 'changed reference action')
            end = bridge.endpoint(incumbent, target, method)
            transition = bridge.joint(incumbent, context, method, graph, kept, target, baseline, end,
                                      base_edit, edit, dict(base=base_trace, trigger=initial['closure']['edit'],
                                                            edit=target_trace), trigger=trigger, substitutions=offer['edges'])
            actions[identity] = edit
            prices.append(transition)
            change = transition['delta_pct']
            item.update(status=transition['status'], weight_id=transition['weight_id'],
                        final_action=list(identity), recovery_pct=-change if change is not None else None,
                        delta_vs_trigger_pct=change, refusals=transition['refusals'])
            choices.append(item)
        except ValueError as error:
            excluded.append(dict(item, reasons=[str(error)]))
    ranked = sorted((item for item in choices if item['status'] == 'priced_grid_proxy'),
                    key=lambda item: (item['delta_vs_trigger_pct'], item['edit']))
    return dict(schema=SCHEMA, trigger=trigger, base_edit=base_edit, uid=incumbent['uid'], method=method,
                requirement=requirement, available=sorted(available), keep_meets_requirement=keep_ok,
                trigger_weight_id=initial['weight_id'], prices=prices, candidates=choices, excluded=excluded,
                ranked=[item['weight_id'] for item in ranked],
                predicted_improvements=[item['weight_id'] for item in ranked if item['recovery_pct'] > 0],
                scope='catalogue lookup and model pricing only; not evidence of discovery, parity or enablement')
