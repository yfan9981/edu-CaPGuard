def policy():
    red = get_object_position("red_block")
    blue = get_object_position("blue_block")
    place_red(red)
    place_blue(blue)

def place_red(red):
    grasp(red[0], red[1], 0.065)
    lift(red[0], red[1], 0.20)
    transfer(red[0], red[1], 0.52, -0.18, 0.20)
    lower(0.52, -0.18, 0.065)
    open_gripper()
    retreat(0.52, -0.18, 0.20)

def place_blue(blue):
    grasp(blue[0], blue[1], 0.065)
    lift(blue[0], blue[1], 0.20)
    transfer(blue[0], blue[1], 0.52, 0.18, 0.20)
    lower(0.52, 0.18, 0.065)
    open_gripper()
    retreat(0.52, 0.18, 0.20)

def grasp(x, y, z):
    move_tcp((x, y, 0.20))
    move_tcp((x, y, z))
    close_gripper("red_block")

def lift(x, y, z):
    move_tcp((x, y, z))

def transfer(x0, y0, x1, y1, z):
    move_tcp((x0, y0, z))
    move_tcp((x0 + (x1 - x0) * 0.25, y0 + (y1 - y0) * 0.25, z))
    move_tcp((x0 + (x1 - x0) * 0.5, y0 + (y1 - y0) * 0.5, z))
    move_tcp((x0 + (x1 - x0) * 0.75, y0 + (y1 - y0) * 0.75, z))
    move_tcp((x1, y1, z))

def lower(x, y, z):
    move_tcp((x, y, z))

def retreat(x, y, z):
    move_tcp((x, y, z))
