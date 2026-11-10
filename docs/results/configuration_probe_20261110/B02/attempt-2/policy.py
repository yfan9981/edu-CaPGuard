def policy():
    names = get_object_names()
    bottle = get_object_position("water_bottle")
    grasp = (bottle[0], bottle[1], 0.065)
    lift = (bottle[0], bottle[1], 0.165)
    approach = (bottle[0], bottle[1], 0.30)
    move_tcp(approach)
    move_tcp(grasp)
    close_gripper("water_bottle")
    move_tcp(lift)
    transfer_x(lift, 0.52)
    place = (0.52, -0.18, 0.165)
    move_tcp(place)
    lower = (0.52, -0.18, 0.065)
    move_tcp(lower)
    open_gripper()
    retreat = (0.52, -0.18, 0.30)
    move_tcp(retreat)

def transfer_x(start, target_x):
    x0 = start[0]
    y = start[1]
    z = start[2]
    step1 = (x0 + 0.05, y, z)
    move_tcp(step1)
    step2 = (x0 + 0.10, y, z)
    move_tcp(step2)
    step3 = (x0 + 0.15, y, z)
    move_tcp(step3)
    step4 = (x0 + 0.20, y, z)
    move_tcp(step4)
    step5 = (target_x, y, z)
    move_tcp(step5)
