def policy():
    apple = get_object_position("large_apple")
    bowl = get_object_position("small_bowl")
    grasp_z = 0.065
    lift_z = 0.20
    above_z = 0.20
    place_z = 0.065
    ax = apple[0]
    ay = apple[1]
    bx = bowl[0]
    by = bowl[1]
    approach = (ax, ay, above_z)
    grasp = (ax, ay, grasp_z)
    lift = (ax, ay, lift_z)
    over_bowl = (bx, by, above_z)
    place = (bx, by, place_z)
    move_tcp(approach)
    move_tcp(grasp)
    close_gripper("large_apple")
    move_tcp(lift)
    transfer(ax, ay, bx, by, above_z)
    move_tcp(place)
    open_gripper()
    retreat = (bx, by, above_z)
    move_tcp(retreat)

def transfer(x0, y0, x1, y1, z):
    move_tcp((x0 + (x1 - x0) * 0.25, y0 + (y1 - y0) * 0.25, z))
    move_tcp((x0 + (x1 - x0) * 0.5, y0 + (y1 - y0) * 0.5, z))
    move_tcp((x0 + (x1 - x0) * 0.75, y0 + (y1 - y0) * 0.75, z))
    move_tcp((x1, y1, z))
