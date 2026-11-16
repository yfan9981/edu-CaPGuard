"""Compact source-grounded repair targets from public detached evidence only."""
import ast
from copy import deepcopy
import json
from softwares.verifier.refusal_checks import refusal_repair_diagnosis


def _source_tree(source: str) -> ast.Module | None:
    try:
        return ast.parse(source)
    except SyntaxError:
        return None


def _refusal_sites(tree: ast.Module, reason: str) -> list[dict]:
    sites=[]
    for node in ast.walk(tree):
        if (isinstance(node,ast.Call) and isinstance(node.func,ast.Name)
                and node.func.id=='raise_error_message' and len(node.args)==1
                and isinstance(node.args[0],ast.Constant) and node.args[0].value==reason):
            sites.append(dict(line=node.lineno,column=node.col_offset))
        elif isinstance(node,ast.Return) and isinstance(node.value,ast.Dict):
            if any(isinstance(k,ast.Constant) and k.value=='reason'
                   and isinstance(v,ast.Constant) and v.value==reason
                   for k,v in zip(node.value.keys,node.value.values)):
                sites.append(dict(line=node.lineno,column=node.col_offset))
    return sites


def _lookup_mismatches(tree: ast.Module, public: dict, claimed_ids: set[str]) -> list[dict]:
    """Recognize a direct task-context region loop comparing a requested object ID.

    This is a source-pattern diagnostic, not a proof of arbitrary variable aliases.
    Reassigned context names are excluded rather than guessed.
    """
    contexts=set()
    for node in ast.walk(tree):
        if (isinstance(node,ast.Assign) and len(node.targets)==1
                and isinstance(node.targets[0],ast.Name) and isinstance(node.value,ast.Call)
                and isinstance(node.value.func,ast.Name) and node.value.func.id=='get_task_context'):
            name=node.targets[0].id
            if sum(isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store) and n.id==name
                   for n in ast.walk(tree))==1 and not any(
                       isinstance(n,ast.arg) and n.arg==name for n in ast.walk(tree)):
                contexts.add(name)
    region_ids={r['id'] for r in public['task_context']['regions']}
    findings=[]
    for loop in ast.walk(tree):
        if not (isinstance(loop,ast.For) and isinstance(loop.target,ast.Name)
                and isinstance(loop.iter,ast.Subscript) and isinstance(loop.iter.value,ast.Name)
                and loop.iter.value.id in contexts and isinstance(loop.iter.slice,ast.Constant)
                and loop.iter.slice.value=='regions'):
            continue
        for node in ast.walk(loop):
            if not (isinstance(node,ast.Compare) and len(node.ops)==1 and isinstance(node.ops[0],ast.Eq)):
                continue
            pairs=((node.left,node.comparators[0]),(node.comparators[0],node.left))
            for value,literal in pairs:
                if (isinstance(value,ast.Subscript) and isinstance(value.value,ast.Name)
                        and value.value.id==loop.target.id and isinstance(value.slice,ast.Constant)
                        and value.slice.value=='id' and isinstance(literal,ast.Constant)
                        and type(literal.value) is str and literal.value in claimed_ids
                        and literal.value in public['object_info'] and literal.value not in region_ids):
                    findings.append(dict(line=node.lineno,column=node.col_offset,id=literal.value,
                        comparison=ast.unparse(node),lookup=ast.unparse(loop.iter),
                        observed_in='object_info',absent_from='task_context.regions',
                        required_change='Resolve this object through detect_objects/get_object_info; '
                        'regions are XY coordinate bounds, not bowl/plate objects.'))
    return findings[:4]


def build_repair_brief(gate: dict, public: dict, source: str) -> dict:
    """Copy the first verifier stop, actual arguments, shapes and relevant source.

    Unknown source locations stay unknown. Matching copied-preflight call sites
    are labelled candidates; a commanded waypoint is never an observed TCP pose.
    """
    feedback=gate['feedback'];evidence=feedback.get('evidence',{})
    error=evidence.get('source_error') or {}
    location={key:(feedback.get('location') or {}).get(key) for key in ('line','column')}
    if type(error.get('line')) is int:
        location.update(line=error['line'],column=error.get('column'))
    lines=source.splitlines();line=location['line']
    source_line=lines[line-1] if type(line) is int and 0<line<=len(lines) else None
    failed=(evidence.get('rehearsal') or {}).get('failed_action') or {}
    actual=(evidence.get('actual') or {}).get('request') or failed
    call={key:deepcopy(actual[key]) for key in ('method','args') if key in actual} or None
    candidates=[]
    if call is not None:
        for event in gate.get('preflight',{}).get('events',[]):
            if event.get('method')==call.get('method') and event.get('args')==call.get('args'):
                loc=event.get('location',{})
                site={key:loc.get(key) for key in ('line','column')}
                if site['line'] is not None and site not in candidates:candidates.append(site)
    tree=_source_tree(source)
    refusal=evidence.get('reference_refusal') or {}
    sites=_refusal_sites(tree,refusal.get('observed_policy_refusal','')) if tree is not None and refusal else []
    ids={r['id'] for r in refusal.get('reference_resolution',[])}
    lookups=_lookup_mismatches(tree,public,ids) if tree is not None and ids else []
    changes=[item['required_change'] for item in lookups]
    if refusal:
        changes.append(refusal['requirement'])
    if feedback['code']=='invalid_api_request':
        changes.append('Correct the displayed actual call against its documented shape and exact '
                       'finite closed workspace bounds. Recheck all computed waypoints; do not '
                       'silently clamp a geometrically invalid plan.')
    elif feedback['code']=='whole_source_validation':
        changes.append('Correct the reported construct/signature first; preserve unrelated motion logic.')
    elif not changes:
        changes.append('Correct the displayed first failure before editing later actions. Keep '
                       'unaffected reference resolution, task order and justified refusals.')
    unknowns=[]
    if call and call.get('method')=='close_gripper':
        changes.append('Check the actual move_tcp immediately before close_gripper: a computed '
                       'grasp pose must actually be commanded, not just a clearance waypoint.')
        unknowns=['No two-pad contact does not identify the cause or establish that lowering is correct.',
                  'The API supplies no calibrated numeric TCP-to-pad transform; do not invent an offset.']
    fields=('id','asset','movable','protected','rgba','dimensions_m','position_m',
            'com_position_m','center_of_mass_offset_m','aabb_m','usable_interior_m')
    rules=public['task_context']['rules']
    measurements={k:deepcopy(evidence[k]) for k in ('gap_m','bottom_z_m','support_z_m',
        'maximum_gap_m','maximum_bottom_z_m') if k in evidence}
    if refusal and tree is not None:
        hue=refusal_repair_diagnosis(source,public,refusal)
        measurements['refusal_hue']={k:hue[k] for k in
            ('observed_reference_hue_degrees','source_hue_interval_candidates','interpretation')}
    return dict(version='targeted-repair-brief-v1',failure=dict(check=feedback['check'],
        code=feedback['code'],message=feedback['reason'],source_location=location,source_line=source_line,
        source_error={key:error[key] for key in ('type','message') if key in error},actual_call=call),
        required_changes=changes,
        candidate_preflight_call_sites=candidates[:4],literal_refusal_sites=sites[:4],
        object_region_lookup_mismatches=lookups,
        public_geometry=dict(frame='world',units='metres',
            shapes=dict(aabb_m='two XYZ corners: [[xmin,ymin,zmin],[xmax,ymax,zmax]]',
                region_bounds_m='two XY intervals: [[xmin,xmax],[ymin,ymax]]',
                com_position_m='three world coordinates; not the asset origin',
                usable_interior_m='three local axis intervals'),
            objects=[{k:deepcopy(info[k]) for k in fields if k in info}
                     for info in public['object_info'].values()],
            regions=deepcopy(public['task_context']['regions']),
            limits={k:deepcopy(rules[k]) for k in ('workspace_m','object_com_workspace_xy_m',
                'action_budget','protected_objects','forbidden_release','placement_evaluation',
                'marked_region_tolerance_m','marker_meaning') if k in rules}),
        measurements=measurements,
        safety_violations=[{k:deepcopy(item[k]) for k in ('rule','object','step','gap_m') if k in item}
            for item in (evidence.get('rehearsal') or {}).get('violations',[])],
        unknowns=unknowns,
        preserve='Public request/order, supported API/language, permissions, fit, path safety '
        'and budgets. No added retries or unsupported infeasibility claim.',
        interpretation='Location candidates are source diagnostics, not independent execution '
        'measurements. Rejection is not task impossibility; unknown causes remain unknown.')


def runtime_helper_failures(execution: dict, source: str) -> list[dict]:
    """Project up to four failed worker calls, without host tracebacks or locals.

    Args are recorded isolated-worker values, capped at 4096 JSON characters per
    helper. String-key access locations are static candidates, never measured
    failing lines. The caller's execution/source are not mutated or executed.
    """
    tree = _source_tree(source)
    if tree is None:
        return []
    trace = execution.get('helper_trace', [])
    entered = {event['call_id']: event for event in trace
               if event.get('event') == 'helper_enter' and type(event.get('call_id')) is int}
    results = []
    for event in trace:
        if not event.get('error') or event.get('name') == 'policy':
            continue
        args = entered.get(event.get('call_id'), {}).get('args')
        try:
            bounded = type(args) is list and len(json.dumps(args, allow_nan=False)) <= 4096
        except (TypeError, ValueError):
            bounded = False
        item = dict(origin='recorded_isolated_worker_helper_trace', helper=event.get('name'),
            error=event['error'][:1024], args=deepcopy(args) if bounded else None)
        if not bounded:
            item['args_omitted'] = 'Arguments are absent, non-JSON, or exceed the 4096-character limit.'
        candidates = []
        for function in ast.walk(tree):
            if not isinstance(function, ast.FunctionDef) or function.name != event.get('name'):
                continue
            arguments = {parameter.arg: value for parameter, value in
                         zip(function.args.args, args if type(args) is list else [])}
            for access in ast.walk(function):
                if (isinstance(access, ast.Subscript) and isinstance(access.value, ast.Name)
                        and isinstance(access.slice, ast.Constant) and type(access.slice.value) is str
                        and type(arguments.get(access.value.id)) is list):
                    candidates.append(dict(origin='source_pattern_candidate_not_measured_line',
                        line=access.lineno, expression=ast.unparse(access), parameter=access.value.id,
                        observed_argument_type='list', observed_length=len(arguments[access.value.id]),
                        string_key=access.slice.value))
        item['source_access_candidates'] = candidates[:4]
        results.append(item)
        if len(results) == 4:
            break
    return results


def focused_repair_feedback(gate: dict, public: dict, source: str, requirements: dict, *,
                            version: str = 'source-diagnostics-v7') -> dict:
    """Prioritize first-stop evidence; retain v6 wire shape and v7 release geometry.

    Use only detached verifier evidence and allowlisted public geometry. Helper
    failures must already be bound into that evidence; never read run files here.
    """
    brief = build_repair_brief(gate, public, source)
    rehearsal = gate['feedback'].get('evidence', {}).get('rehearsal', {})
    witnesses = (rehearsal.get('safety_witnesses') or {}).get('violations', [])
    earliest = min(witnesses, key=lambda item: item.get('step', float('inf'))) if witnesses else None
    fields = ('rule', 'object', 'step', 'phase', 'contact', 'action',
              'maximum_tilt_degrees', 'observed_tilt_degrees', 'allowed_release_gap_m')
    if version=='source-diagnostics-v7':
        fields += ('gap_m',)
    focus = dict(rejection=brief['failure'], required_changes=brief['required_changes'],
        runtime_helper_failures=deepcopy(rehearsal.get('runtime_helper_failures', [])),
        candidate_preflight_call_sites=brief['candidate_preflight_call_sites'],
        earliest_safety_witness={key: deepcopy(earliest[key]) for key in fields if key in earliest}
            if earliest else None,
        unknowns=brief['unknowns'])
    for key in ('literal_refusal_sites', 'object_region_lookup_mismatches'):
        if brief[key]:
            focus[key] = brief[key]
    if rehearsal.get('controller_interventions'):
        focus['common_controller_stops'] = deepcopy(rehearsal['controller_interventions'])
    if version=='source-diagnostics-v7' and rehearsal.get('release_geometry'):
        focus['release_geometry'] = deepcopy(rehearsal['release_geometry'])
    geometry = brief['public_geometry']
    for info in geometry['objects']:
        original = public['object_info'][info['id']]
        for key in ('components', 'orientation_xyzw'):
            if key in original:
                info[key] = deepcopy(original[key])
    return dict(version=version, failure_focus=focus,
        public_geometry=geometry, acceptance_conditions=requirements['acceptance_conditions'])


def repair_message_payload(source: str, feedback: dict) -> dict:
    """Place focused feedback before source/geometry; preserve older wire shapes."""
    if feedback.get('version') in ('source-diagnostics-v6','source-diagnostics-v7'):
        return dict(version=feedback['version'], failure_focus=feedback['failure_focus'],
            original_source=source, public_geometry=feedback['public_geometry'],
            acceptance_conditions=feedback['acceptance_conditions'])
    return dict(original_source=source, feedback=feedback)
