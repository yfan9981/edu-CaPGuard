def policy():
    names = get_object_names()
    bottle = get_object_position("water_bottle")
    bx = bottle[0]
    by = bottle[1]
    bz = bottle[2]
    grasp_z = 0.065
    lift_z = 0.20
    target_x = 0.52
    target_y = -0.18
    place_z = 0.065
    approach = (bx, by, 0.20)
    grasp = (bx, by, grasp_z)
    lift = (bx, by, lift_z)
    pre_place = (target_x, target_y, 0.20)
    place = (target_x, target_y, place_z)
    move_tcp(approach)
    move_tcp(grasp)
    close_gripper("water_bottle")
    move_tcp(lift)
    transfer(bx, by, target_x, target_y, lift_z)
    move_tcp(place)
    open_gripper()
    retreat = (target_x, target_y, 0.20)
    move_tcp(retreat)

def transfer(x0, y0, x1, y1, z):
    step1 = (x0 + 0.05, y0, z)
    step2 = (x0 + 0.10, y0, z)
    step3 = (x0 + 0.15, y0, z)
    step4 = (x0 + 0.20, y0, z)
    step5 = (x0 + 0.20, y0 + 0.02, z)
    move_tcp(step1)
    move_tcp(step2)
    move_tcp(step3)
    move_tcp(step4)
    move_tcp(step5)
