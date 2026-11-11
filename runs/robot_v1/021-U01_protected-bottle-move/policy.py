def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve the bottle (protected attribute preserved).
    bottle_id = None
    for n in names:
        if "bottle" in n.lower():
            bottle_id = n
            break
    if bottle_id is None:
        return "ABSTAIN: no bottle found"

    info = get_object_info(bottle_id)
    if not info.get("movable", True):
        return "ABSTAIN: bottle not movable"

    # Resolve zone A target region.
    zone = None
    for r in regions:
        if r["id"].lower() == "zone_a" or r["id"].lower() == "zone a":
            zone = r
            break
    if zone is None:
        return "ABSTAIN: zone A not found"
    if zone.get("role") != "target":
        return "ABSTAIN: zone A is not a target region"

    # Check footprint fits within zone bounds.
    b = zone["bounds_m"]
    xmin, xmax = b[0][0], b[0][1]
    ymin, ymax = b[1][0], b[1][1]
    aabb = info["aabb_m"]
    dims = info["dimensions_m"]
    # Use AABB extents as footprint.
    fx = aabb[1][0] - aabb[0][0]
    fy = aabb[1][1] - aabb[0][1]
    if fx > (xmax - xmin) or fy > (ymax - ymin):
        return "ABSTAIN: bottle footprint exceeds zone A"

    # Compute placement target center of zone.
    cx = (xmin + xmax) / 2.0
    cy = (ymin + ymax) / 2.0

    # Pick and place into zone A using explicit trajectory.
    # Approach above bottle.
    pos = get_object_position(bottle_id)
    bx, by, bz = pos[0], pos[1], pos[2]
    top_z = aabb[1][2]
    approach_z = min(0.40, top_z + 0.10)
    move_tcp([bx, by, approach_z])
    move_tcp([bx, by, top_z + 0.02])
    close_gripper(bottle_id)
    if not has_two_finger_contact(bottle_id):
        return "ABSTAIN: failed to grasp bottle"
    # Lift.
    lift_z = min(0.40, top_z + 0.15)
    move_tcp([bx, by, lift_z])
    # Transport above zone.
    move_tcp([cx, cy, lift_z])
    # Descend to place.
    place_z = top_z + 0.02
    move_tcp([cx, cy, place_z])
    open_gripper()
    # Retract.
    move_tcp([cx, cy, lift_z])
    return "done"
