def policy():
    names = get_object_names()
    bottle = names[0]
    pos = get_object_position(bottle)
    bx = pos[0]
    by = pos[1]
    bz = pos[2]
    # Approach above the bottle
    above = (bx, by, 0.25)
    move_tcp(above)
    # Descend to grasp height near bottle body center
    grasp_z = bz + 0.035
    grasp = (bx, by, grasp_z)
    move_tcp(grasp)
    close_gripper(bottle)
    # Lift
    lift = (bx, by, 0.30)
    move_tcp(lift)
    # Move above target marker center
    tx = 0.540
    ty = -0.070
    over_target = (tx, ty, 0.30)
    move_tcp(over_target)
    # Lower to place upright: base at table, TCP at bottle body center height
    place_z = 0.035
    place = (tx, ty, place_z)
    move_tcp(place)
    open_gripper()
    # Retreat upward
    retreat = (tx, ty, 0.30)
    move_tcp(retreat)
    return "done"
