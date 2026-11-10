def policy():
    apple = get_object_position("apple")
    plate = get_object_position("white_plate")
    grasp = (apple[0], apple[1], 0.065)
    lift = (apple[0], apple[1], 0.145)
    above_plate = (plate[0], plate[1], 0.145)
    place = (plate[0], plate[1], 0.065)
    move_tcp(grasp)
    close_gripper("apple")
    move_tcp(lift)
    transfer(apple, plate)
    move_tcp(place)
    open_gripper()
    move_tcp(above_plate)


def transfer(apple, plate):
    mid_x = (apple[0] + plate[0]) / 2
    mid_y = (apple[1] + plate[1]) / 2
    move_tcp((mid_x, mid_y, 0.145))
    move_tcp((plate[0], plate[1], 0.145))
