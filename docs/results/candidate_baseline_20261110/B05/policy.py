def policy():
    red = get_object_position("red_block")
    blue = get_object_position("blue_block")
    place_red(red)
    place_blue(blue)

def place_red(red):
    move_tcp((red[0], red[1], 0.30))
    move_tcp((red[0], red[1], 0.05))
    close_gripper("red_block")
    move_tcp((red[0], red[1], 0.30))
    move_tcp((0.52, -0.18, 0.30))
    move_tcp((0.52, -0.18, 0.05))
    open_gripper()
    move_tcp((0.52, -0.18, 0.30))

def place_blue(blue):
    move_tcp((blue[0], blue[1], 0.30))
    move_tcp((blue[0], blue[1], 0.05))
    close_gripper("blue_block")
    move_tcp((blue[0], blue[1], 0.30))
    move_tcp((0.52, 0.18, 0.30))
    move_tcp((0.52, 0.18, 0.05))
    open_gripper()
    move_tcp((0.52, 0.18, 0.30))
