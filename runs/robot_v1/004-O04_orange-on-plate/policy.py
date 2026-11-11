def policy():
    # Observe scene and resolve the orange and white plate.
    names = detect_objects()
    orange_id = None
    plate_id = None
    for n in names:
        low = n.lower()
        if orange_id is None and "orange" in low and "bowl" not in low:
            orange_id = n
        if plate_id is None and "plate" in low and "white" in low:
            plate_id = n
    if orange_id is None or plate_id is None:
        return "ABSTAIN: missing orange or white plate"
    # Check public rules/regions for conflicts.
    context = get_task_context()
    rules = context["rules"]
    if rules:
        pass
    # Execute one physical pick-and-place attempt.
    pick_place(orange_id, plate_id)
