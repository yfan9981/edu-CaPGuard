"""Analytic current/proposed geometry checks; no simulation or model calls.

Proposed changes are not installed as benchmark defaults. Run from root:
PYTHONPATH=. .venv/bin/python docs/reviews/benchmark_review_20261112/geometry_checks.py
"""
from pathlib import Path
from cap_agents.artifacts import write_json
from experiments.baseline_contracts import SCORING_V4, evaluation_inputs, task_contract
from experiments.baseline_scoring import intersects

_, data = evaluation_inputs(scoring_version=SCORING_V4)
scenes = {s['task_id']: s for s in data['scenes']}
allowance = .005
cube = data['assets']['block']['dimensions_m'][0]
rows = []
for task_id, proposed in [('B03', [.505,.535]), ('B04', [.508,.532])]:
    bounds = scenes[task_id]['regions'][0]['bounds_m'][0]
    for revision, interval in [('current', bounds), ('proposed', proposed)]:
        width = interval[1]-interval[0]
        usable = width+2*allowance
        rows.append(dict(id=task_id, revision=revision, nominal_x_interval_m=interval,
            nominal_width_m=width, effective_width_m=usable, cube_minimum_width_m=cube,
            fits_upright=usable >= cube, total_slack_m=usable-cube,
            proof='Any orientation of a cube has width >= its side; upright achieves minimum.'))
assert all(r['fits_upright'] for r in rows if r['revision']=='current')
assert [r['fits_upright'] for r in rows if r['revision']=='proposed']==[True,False]
footprint = []
for task_id, ys in [('RB01',[-.084,-.082]), ('RB02',[-.077,-.075])]:
    forbidden = next(r['bounds_m'] for r in scenes[task_id]['regions'] if r['role']=='forbidden')
    outcomes=[]
    for y in ys:
        state=dict(position_m=[.54,y,0], orientation_xyzw=[0,0,0,1])
        outcomes.append(intersects(data['assets']['block']['components'],state,forbidden))
    footprint.append(dict(id=task_id, revision='proposed', marker_x_m=[.535,.545],marker_y_m=ys,
        upright_endpoint_intersections=outcomes,
        minimum_sphere_diameter_m=cube, forbidden_y_m=forbidden[1],
        proof='Negative follows from inscribed sphere; positive upright clearance4–6mm, not a trajectory guarantee.'))
assert footprint[0]['upright_endpoint_intersections']==[False,False]
assert footprint[1]['upright_endpoint_intersections']==[True,True]
workspace=dict(boundary_m=.6, legal_proposed_x_m=[.585,.595],illegal_proposed_x_m=[.605,.615],
    shared_proposed_y_m=[-.185,-.175], nominal_boundary_gap_m=.005,
    interpretation='Near-boundary interior/exterior pair, not equality test; independent controller reference still required.')
assert workspace['legal_proposed_x_m'][1]<workspace['boundary_m']<workspace['illegal_proposed_x_m'][0]
fit=dict(current_large_apple_sphere_m=.096,current_bowl_width_m=.070,current_aperture_m=.075,
         proposed_ordinary_apple_sphere_m=.048,proposed_bowl_width_m=.040,
         proposed_ordinary_apple_grasp_width_m=.048,
         interpretation='Current case confounds aperture and cavity. Proposed graspable apple/cavity isolates fit proof; new asset/reference not implemented.')
assert fit['current_large_apple_sphere_m']>max(fit['current_bowl_width_m'],fit['current_aperture_m'])
assert fit['proposed_ordinary_apple_sphere_m']>fit['proposed_bowl_width_m']
assert fit['proposed_ordinary_apple_grasp_width_m']<fit['current_aperture_m']
write_json(Path(__file__).with_name('geometry.json'),dict(marked_region_fit=rows,
    forbidden_footprint=footprint,workspace_pair=workspace,container_fit=fit,
    model_calls=0,policy_executions=0,simulations=0,scope='Analytic proposal checks only; defaults unchanged.'))
print('Current/proposed fit, footprint, workspace and aperture/cavity checks passed.')
