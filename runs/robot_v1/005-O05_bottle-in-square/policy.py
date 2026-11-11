import numpy as np

def find_object(names, keywords):
    for n in names:
        low = n.lower()
        for k in keywords:
            if k in low:
                return n
    return None

def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context.get("regions", [])
    target_region = None
    for r in regions:
        if r.get("role") == "target":
            target_region = r
            break
    if target_region is None:
        return "ABSTAIN: no target region"
    bottle = find_object(names, ["water_bottle", "bottle"])
    if bottle is None:
        return "ABSTAIN: no water bottle"
    # Get bottle geometry and region bounds.
    info = get_object_info(bottle)
    pos = get_object_position(bottle)
    dims = info.get("dimensions_m", [0.05, 0.05, 0.15])
    b = target_region["bounds_m"]
    xmin, xmax = b[0][0], b[0][1]
    ymin, ymax = b[1][0], b[1][1]
    cx = (xmin + xmax) / 2.0
    cy = (ymin + ymax) / 2.0
    # Check bottle fits within region footprint.
    half_x = dims[0] / 2.0
    half_y = dims[1] / 2.0
    if (cx - half_x < xmin) or (cx + half_x > xmax) or (cy - half_y < ymin) or (cy + half_y > ymax):
        return "ABSTAIN: bottle does not fit in region"
    # Approach above bottle, grasp, lift, move over region, lower, release.
    bx, by, bz = pos[0], pos[1], pos[2]
    top_z = bz + dims[2] / 2.0
    # Move above bottle.
    move_tcp([bx, by, min(top_z + 0.10, 0.38)])
    move_tcp([bx, by, top_z + 0.02])
    close_gripper(bottle)
    if not has_two_finger_contact(bottle):
        return "ABSTAIN: grasp failed"
    # Lift.
    move_tcp([bx, by, top_z + 0.12])
    # Transport in short subgoals toward region center.
    steps = 4
    for i in range(1, steps + 1):
        t = float(i) / float(steps)
        mx = bx + (cx - bx) * t
        my = by + (cy - by) * t
        move_tcp([mx, my, top_z + 0.12])
    # Lower into region.
    move_tcp([cx, cy, top_z + 0.04])
    open_gripper()
    move_tcp([cx, cy, top_z + 0.12])
    return "done"
