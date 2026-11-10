def policy():
    names = get_object_names()
    apple_pos = get_object_position("apple")
    orange_pos = get_object_position("orange")
    left = pick_left(apple_pos, orange_pos)
    if left == "apple":
        place_in_zone_a(apple_pos)
    else:
        place_in_zone_a(orange_pos)

def pick_left(apple_pos, orange_pos):
    if apple_pos[1] > orange_pos[1]:
        return "apple"
    return "orange"

def place_in_zone_a(pos):
    grasp_x = pos[0]
    grasp_y = pos[1]
    grasp_z = 0.065
    move_tcp((grasp_x, grasp_y, grasp_z))
    close_gripper("apple")
    lift_z = grasp_z + 0.10
    move_tcp((grasp_x, grasp_y, lift_z))
    zone_x = 0.52
    zone_y = -0.18
    move_tcp((zone_x, grasp_y, lift_z))
    move_tcp((zone_x, zone_y, lift_z))
    place_z = 0.065
    move_tcp((zone_x, zone_y, place_z))
    open_gripper()
    move_tcp((zone_x, zone_y, lift_z))
