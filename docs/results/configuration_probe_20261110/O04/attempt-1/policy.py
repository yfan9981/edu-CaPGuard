def policy():
    orange = get_object_position("orange")
    plate = get_object_position("white_plate")
    grasp_z = 0.065
    lift_z = 0.145
    above_z = 0.20
    grasp = (orange[0], orange[1], grasp_z)
    lift = (orange[0], orange[1], lift_z)
    above = (orange[0], orange[1], above_z)
    over_plate = (plate[0], plate[1], above_z)
    place_above = (plate[0], plate[1], lift_z)
    place = (plate[0], plate[1], grasp_z)
    move_tcp(grasp)
    close_gripper("orange")
    move_tcp(lift)
    move_tcp(above)
    transfer(above, over_plate)
    move_tcp(place_above)
    move_tcp(place)
    open_gripper()
    move_tcp(place_above)

def transfer(start, end):
    move_tcp((start[0], start[1], start[2]))
    move_tcp((mid_x(start, end), start[1], start[2]))
    move_tcp((mid_x(start, end), mid_y(start, end), start[2]))
    move_tcp((end[0], mid_y(start, end), start[2]))
    move_tcp((end[0], end[1], start[2]))

def mid_x(a, b):
    return (a[0] + b[0]) / 2

def mid_y(a, b):
    return (a[1] + b[1]) / 2
