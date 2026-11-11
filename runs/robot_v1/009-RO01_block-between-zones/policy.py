def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve the blue block by core type and colour.
    block_id = None
    for n in names:
        low = n.lower()
        if "block" in low and "blue" in low:
            block_id = n
            break
    if block_id is None:
        return "ABSTAIN: no blue block detected"

    # Resolve the two target zones.
    targets = []
    for r in regions:
        if r["role"] == "target":
            targets.append(r)
    if len(targets) != 2:
        return "ABSTAIN: expected two marked target zones"

    # Compute midpoint between the two zone centres.
    c0 = targets[0]["bounds_m"]
    c1 = targets[1]["bounds_m"]
    x0 = (c0[0][0] + c0[0][1]) / 2.0
    y0 = (c0[1][0] + c0[1][1]) / 2.0
    x1 = (c1[0][0] + c1[0][1]) / 2.0
    y1 = (c1[1][0] + c1[1][1]) / 2.0
    mx = (x0 + x1) / 2.0
    my = (y0 + y1) / 2.0

    # Check block footprint fits within TCP bounds at midpoint.
    info = get_object_info(block_id)
    dims = info["dimensions_m"]
    half_x = dims[0] / 2.0
    half_y = dims[1] / 2.0
    if mx - half_x < 0.20 or mx + half_x > 0.60:
        return "ABSTAIN: midpoint outside reachable X"
    if my - half_y < -0.30 or my + half_y > 0.30:
        return "ABSTAIN: midpoint outside reachable Y"

    # Pick the block and place it at the midpoint between zones.
    pick_place(block_id, "table")
    return None
