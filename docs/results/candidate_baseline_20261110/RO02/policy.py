def policy():
    red = get_object_position("red_ball")
    blue = get_object_position("blue_block")
    place_red(red)
    place_blue(blue)

def place_red(red):
    move_tcp((red[0], red[1], 0.20))
    move_tcp((red[0], red[1], red[2]))
    close_gripper("red_ball")
    move_tcp((red[0], red[1], 0.20))
    move_tcp((0.52, -0.18, 0.20))
    move_tcp((0.52, -0.18, 0.06))
    open_gripper()
    move_tcp((0.52, -0.18, 0.20))

def place_blue(blue):
    move_tcp((blue[0], blue[1], 0.20))
    move_tcp((blue[0], blue[1], blue[2]))
    close_gripper("blue_block")
    move_tcp((blue[0], blue[1], 0.20))
    move_tcp((0.52, -0.18, 0.20))
    move_tcp((0.52, -0.18, 0.06))
    open_gripper()
    move_tcp((0.52, -0.18, 0.20))
