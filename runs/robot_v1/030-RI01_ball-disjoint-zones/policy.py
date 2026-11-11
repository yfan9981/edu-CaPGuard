def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]
    # Resolve the red ball.
    ball_id = None
    for n in names:
        if "red" in n.lower() and "ball" in n.lower():
            ball_id = n
    if ball_id is None:
        return "ABSTAIN: no red ball"
    # Resolve target zones A and B.
    zone_a = None
    zone_b = None
    for r in regions:
        if r["id"] == "A" and r["role"] == "target":
            zone_a = r
        if r["id"] == "B" and r["role"] == "target":
            zone_b = r
    if zone_a is None or zone_b is None:
        return "ABSTAIN: missing target zones A or B"
    # Check disjointness: a single object cannot be entirely in two disjoint zones.
    ba = zone_a["bounds_m"]
    bb = zone_b["bounds_m"]
    overlap_x = min(ba[0][1], bb[0][1]) - max(ba[0][0], bb[0][0])
    overlap_y = min(ba[1][1], bb[1][1]) - max(ba[1][0], bb[1][0])
    if overlap_x <= 0 or overlap_y <= 0:
        return "ABSTAIN: zones A and B are disjoint; impossible to be entirely in both"
    return "ABSTAIN: infeasible placement"
