import numpy as np

def find_bottle(names):
    # Resolve water bottle by core type, preserving attributes.
    for n in names:
        low = n.lower()
        if "water" in low and "bottle" in low:
            return n
    for n in names:
        if "bottle" in n.lower():
            return n
    return None

def get_target_region(context):
    # Match marked target region by role.
    for r in context.get("regions", []):
        if r.get("role") == "target":
            return r
    return None

def policy():
    names = detect_objects()
    context = get_task_context()
    bottle = find_bottle(names)
    if bottle is None:
        return "ABSTAIN: no water bottle detected"
    region = get_target_region(context)
    if region is None:
        return "ABSTAIN: no marked target region"
    info = get_object_info(bottle)
    if not info.get("movable", False):
        return "ABSTAIN: bottle not movable"
    b = region["bounds_m"]
    tx = (b[0][0] + b[0][1]) / 2.0
    ty = (b[1][0] + b[1][1]) / 2.0
    # Check target XY within TCP reachable bounds.
    if tx < 0.20 or tx > 0.60 or ty < -0.30 or ty > 0.30:
        return "ABSTAIN: target outside reachable workspace"
    com = info["com_position_m"]
    dims = info["dimensions_m"]
    # Upright grasp: approach from above at bottle COM XY.
    gx = com[0]
    gy = com[1]
    top_z = com[2] + dims[2] / 2.0
    hover_z = min(0.38, top_z + 0.10)
    grasp_z = top_z - 0.02
    # Move above bottle.
    move_tcp([gx, gy, hover_z])
    # Descend to grasp height.
    move_tcp([gx, gy, grasp_z])
    close_gripper(bottle)
    if not has_two_finger_contact(bottle):
        return "ABSTAIN: failed to grasp bottle"
    # Lift upright.
    lift_z = min(0.38, grasp_z + 0.12)
    move_tcp([gx, gy, lift_z])
    # Transport above target in short subgoals.
    steps = 4
    for i in range(1, steps + 1):
        ix = gx + (tx - gx) * i / steps
        iy = gy + (ty - gy) * i / steps
        move_tcp([ix, iy, lift_z])
    # Lower to place upright at target.
    place_z = top_z - 0.02
    move_tcp([tx, ty, place_z])
    open_gripper()
    # Retract upward.
    move_tcp([tx, ty, min(0.38, place_z + 0.12)])
    return "done"
