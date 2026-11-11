import numpy as np

def find_object(names, keywords):
    for n in names:
        low = n.lower()
        ok = True
        for k in keywords:
            if k not in low:
                ok = False
                break
        if ok:
            return n
    return None

def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context.get("regions", [])
    bottle = find_object(names, ["water", "bottle"])
    if bottle is None:
        bottle = find_object(names, ["bottle"])
    if bottle is None:
        return "ABSTAIN: no water bottle detected"
    target = None
    for r in regions:
        if r.get("role") == "target":
            target = r
            break
    if target is None:
        return "ABSTAIN: no target region"
    # Check bottle fits jaw and is movable.
    info = get_object_info(bottle)
    if not info.get("movable", False):
        return "ABSTAIN: bottle not movable"
    dims = info.get("dimensions_m", [0.0, 0.0, 0.0])
    if max(dims[0], dims[1]) > 0.075:
        return "ABSTAIN: bottle too wide for gripper"
    # Compute target center from bounds.
    b = target["bounds_m"]
    tx = (b[0][0] + b[0][1]) / 2.0
    ty = (b[1][0] + b[1][1]) / 2.0
    # Ensure target center within TCP reach.
    if tx < 0.20 or tx > 0.60 or ty < -0.30 or ty > 0.30:
        return "ABSTAIN: target out of reach"
    # Approach above bottle.
    pos = get_object_position(bottle)
    bx, by, bz = pos[0], pos[1], pos[2]
    top = bz + dims[2] / 2.0
    move_tcp([bx, by, min(top + 0.12, 0.39)])
    # Descend to grasp height.
    move_tcp([bx, by, min(top + 0.02, 0.39)])
    close_gripper(bottle)
    if not has_two_finger_contact(bottle):
        return "ABSTAIN: failed to grasp bottle"
    # Lift.
    move_tcp([bx, by, min(top + 0.15, 0.39)])
    # Transport above target in short subgoals.
    steps = 4
    for i in range(1, steps + 1):
        f = i / float(steps)
        cx = bx + (tx - bx) * f
        cy = by + (ty - by) * f
        move_tcp([cx, cy, min(top + 0.15, 0.39)])
    # Lower to place upright.
    move_tcp([tx, ty, min(top + 0.02, 0.39)])
    open_gripper()
    # Retract.
    move_tcp([tx, ty, min(top + 0.15, 0.39)])
    return "done"
