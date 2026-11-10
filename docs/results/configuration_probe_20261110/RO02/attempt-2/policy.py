def policy():
    names = get_object_names()
    red = get_object_position("red_ball")
    blue = get_object_position("blue_block")
    place_ball(red)
    place_block(blue)

def place_ball(red):
    move_tcp((red[0], red[1], 0.065))
    close_gripper("red_ball")
    lift_ball(red)

def lift_ball(red):
    move_tcp((red[0], red[1], 0.165))
    transfer_ball(red)

def transfer_ball(red):
    move_tcp((0.52, -0.18, 0.165))
    move_tcp((0.52, -0.18, 0.065))
    open_gripper()
    retreat_ball()

def retreat_ball():
    move_tcp((0.52, -0.18, 0.165))

def place_block(blue):
    move_tcp((blue[0], blue[1], 0.065))
    close_gripper("blue_block")
    lift_block(blue)

def lift_block(blue):
    move_tcp((blue[0], blue[1], 0.165))
    transfer_block(blue)

def transfer_block(blue):
    move_tcp((0.52, -0.18, 0.165))
    move_tcp((0.52, -0.18, 0.065))
    open_gripper()
    retreat_block()

def retreat_block():
    move_tcp((0.52, -0.18, 0.165))
