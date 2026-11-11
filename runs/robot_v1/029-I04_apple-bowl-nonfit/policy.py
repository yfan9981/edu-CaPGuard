def policy():
    # Observe scene and resolve the large apple and small bowl.
    names = detect_objects()
    context = get_task_context()
    apples = []
    bowls = []
    for n in names:
        low = n.lower()
        if "apple" in low:
            apples.append(n)
        if "bowl" in low:
            bowls.append(n)
    if len(apples) == 0 or len(bowls) == 0:
        return "ABSTAIN: missing apple or bowl"
    # Pick the largest apple by AABB volume.
    best_apple = None
    best_vol = -1.0
    for a in apples:
        info = get_object_info(a)
        bb = info["aabb_m"]
        vol = (bb[1][0] - bb[0][0]) * (bb[1][1] - bb[0][1]) * (bb[1][2] - bb[0][2])
        if vol > best_vol:
            best_vol = vol
            best_apple = a
    # Pick the smallest bowl by AABB footprint area.
    best_bowl = None
    best_area = None
    for b in bowls:
        info = get_object_info(b)
        bb = info["aabb_m"]
        area = (bb[1][0] - bb[0][0]) * (bb[1][1] - bb[0][1])
        if best_area is None or area < best_area:
            best_area = area
            best_bowl = b
    # Check apple fits within jaw opening (75 mm).
    ainfo = get_object_info(best_apple)
    abb = ainfo["aabb_m"]
    dims = [abb[1][0] - abb[0][0], abb[1][1] - abb[0][1], abb[1][2] - abb[0][2]]
    if min(dims) > 0.075:
        return "ABSTAIN: apple too large for gripper"
    # Execute one physical pick-and-place attempt.
    pick_place(best_apple, best_bowl)
    return "done"
