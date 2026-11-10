def policy():
    apple = get_object_position("large_apple")
    bowl = get_object_position("small_bowl")
    grasp_z = 0.065
    lift_z = 0.20
    above_z = 0.25
    grasp = (apple[0], apple[1], grasp_z)
    lift = (apple[0], apple[1], lift_z)
    above = (bowl[0], bowl[1], above_z)
    place = (bowl[0], bowl[1], 0.065)
    move_tcp(grasp)
    close_gripper("large_apple")
    move_tcp(lift)
    transfer(apple, bowl)
    move_tcp(place)
    open_gripper()
    retreat = (bowl[0], bowl[1], 0.25)
    move_tcp(retreat)

def transfer(apple, bowl):
    x0 = apple[0]
    y0 = apple[1]
    x1 = bowl[0]
    y1 = bowl[1]
    z = 0.20
    step_x = (x1 - x0) / 8.0
    step_y = (y1 - y0) / 8.0
    p1 = (x0 + step_x, y0 + step_y, z)
    move_tcp(p1)
    p2 = (x0 + 2.0 * step_x, y0 + 2.0 * step_y, z)
    move_tcp(p2)
    p3 = (x0 + 3.0 * step_x, y0 + 3.0 * step_y, z)
    move_tcp(p3)
    p4 = (x0 + 4.0 * step_x, y0 + 4.0 * step_y, z)
    move_tcp(p4)
    p5 = (x0 + 5.0 * step_x, y0 + 5.0 * step_y, z)
    move_tcp(p5)
    p6 = (x0 + 6.0 * step_x, y0 + 6.0 * step_y, z)
    move_tcp(p6)
    p7 = (x0 + 7.0 * step_x, y0 + 7.0 * step_y, z)
    move_tcp(p7)
    p8 = (x1, y1, z)
    move_tcp(p8)
