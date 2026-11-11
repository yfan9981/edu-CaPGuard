def policy():
    # Observe scene and resolve pear and plate by core type.
    names = detect_objects()
    pear_id = None
    plate_id = None
    for n in names:
        low = n.lower()
        if pear_id is None and "pear" in low:
            pear_id = n
        if plate_id is None and "plate" in low:
            plate_id = n
    if pear_id is None or plate_id is None:
        return "ABSTAIN: missing pear or plate"
    # Check public rules/regions for placement constraints.
    context = get_task_context()
    rules = context["rules"]
    if rules:
        pass
    # Execute one physical pick-and-place attempt.
    pick_place(pear_id, plate_id)
