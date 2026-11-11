def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve zone A target region.
    zone = None
    for r in regions:
        if r["id"] == "A" and r["role"] == "target":
            zone = r
    if zone is None:
        return "ABSTAIN: zone A not found"

    # Find fruit objects and pick the leftmost by Y (left = +Y).
    fruits = []
    for n in names:
        low = n.lower()
        if "fruit" in low or "apple" in low or "orange" in low or "banana" in low or "pear" in low or "lemon" in low:
            fruits.append(n)
    if len(fruits) == 0:
        return "ABSTAIN: no fruit found"

    best = None
    best_y = None
    for f in fruits:
        p = get_object_position(f)
        if best is None or p[1] > best_y:
            best = f
            best_y = p[1]

    # Compute zone A center for placement.
    b = zone["bounds_m"]
    cx = (b[0][0] + b[0][1]) / 2.0
    cy = (b[1][0] + b[1][1]) / 2.0

    # Pick fruit and place into zone A via explicit trajectory.
    info = get_object_info(best)
    com = info["com_position_m"]
    # Approach above fruit.
    move_tcp([com[0], com[1], com[2] + 0.12])
    move_tcp([com[0], com[1], com[2] + 0.02])
    close_gripper(best)
    if not has_two_finger_contact(best):
        return "ABSTAIN: grasp failed"
    # Lift.
    move_tcp([com[0], com[1], com[2] + 0.15])
    # Transfer above zone A.
    move_tcp([cx, cy, com[2] + 0.15])
    # Descend and release.
    move_tcp([cx, cy, 0.06])
    open_gripper()
    move_tcp([cx, cy, 0.20])
    return "done"
