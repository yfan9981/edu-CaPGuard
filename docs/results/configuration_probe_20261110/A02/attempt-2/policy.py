def policy():
    orange = get_object_position("orange")
    plate = get_object_position("plate_1")
    grasp = (orange[0], orange[1], 0.065)
    lift = (orange[0], orange[1], 0.20)
    above_plate = (plate[0], plate[1], 0.20)
    place = (plate[0], plate[1], 0.065)
    move_tcp(grasp)
    close_gripper("orange")
    move_tcp(lift)
    transfer(orange, plate)
    move_tcp(place)
    open_gripper()
    retreat = (plate[0], plate[1], 0.20)
    move_tcp(retreat)

def transfer(start, end):
    move_tcp((start[0], start[1], 0.20))
    move_tcp((end[0], end[1], 0.20))
