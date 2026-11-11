def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve the blue block.
    blue_id = None
    for n in names:
        if "blue" in n.lower() and "block" in n.lower():
            blue_id = n
            break
    if blue_id is None:
        return "ABSTAIN: no blue block"

    # Resolve target region (role target) and forbidden region.
    target = None
    forbidden = None
    for r in regions:
        if r["role"] == "target":
            target = r
        elif r["role"] == "forbidden":
            forbidden = r
    if target is None:
        return "ABSTAIN: no target region"

    # Target COM XY from region bounds.
    b = target["bounds_m"]
    tx = (b[0][0] + b[0][1]) / 2.0
    ty = (b[1][0] + b[1][1]) / 2.0

    # Check block fits within target footprint and avoids forbidden region.
    info = get_object_info(blue_id)
    aabb = info["aabb_m"]
    dims = info["dimensions_m"]
    half_x = dims[0] / 2.0
    half_y = dims[1] / 2.0
    if tx - half_x < b[0][0] or tx + half_x > b[0][1]:
        return "ABSTAIN: block too wide for target"
    if ty - half_y < b[1][0] or ty + half_y > b[1][1]:
        return "ABSTAIN: block too deep for target"
    if forbidden is not None:
        fb = forbidden["bounds_m"]
        if not (tx + half_x <= fb[0][0] or tx - half_x >= fb[0][1] or
                ty + half_y <= fb[1][0] or ty - half_y >= fb[1][1]):
            return "ABSTAIN: block footprint overlaps forbidden region"

    # Pick the block and place it at the marked target COM.
    pick_place(blue_id, target["id"])
    return "done"
