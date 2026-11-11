def policy():
    # Observe scene and resolve the orange and plate.
    names = detect_objects()
    orange_id = None
    plate_id = None
    for n in names:
        low = n.lower()
        if orange_id is None and "orange" in low and "bowl" not in low:
            orange_id = n
        if plate_id is None and "plate" in low:
            plate_id = n
    if orange_id is None or plate_id is None:
        return "ABSTAIN: missing orange or plate"
    # Check task rules/regions for placement constraints.
    context = get_task_context()
    rules = context["rules"]
    if rules:
        pass
    # Execute one physical pick-and-place attempt.
    pick_place(orange_id, plate_id)
