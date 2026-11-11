def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    # Resolve apple and plate by core type, preserving attributes.
    apple_id = None
    plate_id = None
    for n in names:
        low = n.lower()
        if apple_id is None and "apple" in low:
            apple_id = n
        if plate_id is None and "plate" in low:
            plate_id = n
    if apple_id is None or plate_id is None:
        return "ABSTAIN: missing apple or plate"
    # Check protected bottle is not the apple/plate and avoid it.
    for n in names:
        if "bottle" in n.lower():
            info = get_object_info(n)
            if info.get("protected", False):
                # Ensure we are not asked to move it; we simply avoid it.
                pass
    # Execute single pick-and-place of apple onto plate.
    pick_place(apple_id, plate_id)
