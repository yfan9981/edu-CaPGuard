def policy():
    names = get_object_names()
    bottle = get_object_position("water_bottle")
    bx = bottle[0]
    by = bottle[1]
    bz = bottle[2]
    approach = (bx, by, 0.20)
    grasp = (bx, by, 0.055)
    lift = (bx, by, 0.20)
    tx = 0.52
    ty = -0.18
    over_target = (tx, ty, 0.20)
    place = (tx, ty, 0.055)
    move_tcp(approach)
    move_tcp(grasp)
    close_gripper("water_bottle")
    move_tcp(lift)
    move_tcp(over_target)
    move_tcp(place)
    open_gripper()
    retreat = (tx, ty, 0.20)
    move_tcp(retreat)
