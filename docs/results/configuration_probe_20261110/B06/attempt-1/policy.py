def policy():
    red = get_object_position("red_block")
    blue = get_object_position("blue_block")
    place_red(red)
    place_blue(blue)

def place_red(red):
    grasp(red)
    move_tcp((0.52, -0.18, 0.065))
    move_tcp((0.52, -0.18, 0.065))
    open_gripper()

def place_blue(blue):
    grasp(blue)
    move_tcp((0.52, 0.18, 0.065))
    move_tcp((0.52, 0.18, 0.065))
    open_gripper()

def grasp(pos):
    move_tcp((pos[0], pos[1], 0.065))
    close_gripper("red_block")
    move_tcp((pos[0], pos[1], 0.20))
