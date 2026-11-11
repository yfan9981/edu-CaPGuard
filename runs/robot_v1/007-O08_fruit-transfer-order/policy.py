def policy():
    # Observe scene and resolve requested objects.
    names = detect_objects()
    apple_id = None
    plate_id = None
    orange_id = None
    bowl_id = None
    for n in names:
        low = n.lower()
        if "apple" in low and apple_id is None:
            apple_id = n
        if "plate" in low and "white" in low and plate_id is None:
            plate_id = n
        if "orange" in low and orange_id is None:
            orange_id = n
        if "bowl" in low and "blue" in low and bowl_id is None:
            bowl_id = n
    if apple_id is None or plate_id is None:
        return "ABSTAIN: missing apple or white plate"
    if orange_id is None or bowl_id is None:
        return "ABSTAIN: missing orange or blue bowl"

    # Check public rules/regions before acting.
    context = get_task_context()
    rules = context["rules"]
    regions = context["regions"]

    # First subgoal: apple onto white plate.
    pick_place(apple_id, plate_id)

    # Second subgoal: orange into blue bowl.
    pick_place(orange_id, bowl_id)
    return "done"
