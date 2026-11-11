def policy():
    # Observe scene and task constraints.
    names = detect_objects()
    context = get_task_context()
    regions = context["regions"]

    # Resolve the plate (target) from observations.
    plate_id = None
    for n in names:
        low = n.lower()
        if "plate" in low:
            plate_id = n
            break
    if plate_id is None:
        return "ABSTAIN: no plate found"

    # Resolve fruit objects (exclude the plate and table).
    fruits = []
    for n in names:
        low = n.lower()
        if "plate" in low or low == "table":
            continue
        if "fruit" in low or "apple" in low or "banana" in low or "orange" in low or "pear" in low or "peach" in low or "grape" in low or "lemon" in low or "plum" in low or "berry" in low:
            fruits.append(n)
    if len(fruits) == 0:
        return "ABSTAIN: no fruit found"

    # Check target region rules if a target region exists.
    target_region = None
    for r in regions:
        if r["role"] == "target":
            target_region = r
            break

    # Place each remaining fruit onto the plate.
    for f in fruits:
        pick_place(f, plate_id)

    return "done"
