def policy():
    bottle = get_object_position("water_bottle")
    plate = get_object_position("white_plate")
    grasp_z = 0.065
    lift_z = 0.145
    place_x = 0.52
    place_y = -0.18
    place_z = 0.065
    approach = (bottle[0], bottle[1], 0.20)
    grasp = (bottle[0], bottle[1], grasp_z)
    lift = (bottle[0], bottle[1], lift_z)
    pre_place = (place_x, place_y, lift_z)
    place = (place_x, place_y, place_z)
    retreat = (place_x, place_y, 0.20)
    move_tcp(approach)
    move_tcp(grasp)
    close_gripper("water_bottle")
    move_tcp(lift)
    transfer(pre_place)
    move_tcp(place)
    open_gripper()
    move_tcp(retreat)

def transfer(target):
    move_tcp(target)
