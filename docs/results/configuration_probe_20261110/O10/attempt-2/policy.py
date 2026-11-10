def policy():
    apple = get_object_position("apple")
    plate = get_object_position("white_plate")
    grasp = (apple[0], apple[1], 0.065)
    lift = (apple[0], apple[1], 0.145)
    above_plate = (plate[0], plate[1], 0.145)
    place = (plate[0], plate[1], 0.065)
    approach(grasp)
    close_gripper("apple")
    move_tcp(lift)
    transfer(lift, above_plate)
    move_tcp(place)
    open_gripper()
    retreat = (plate[0], plate[1], 0.20)
    move_tcp(retreat)

def approach(target):
    move_tcp(target)

def transfer(start, end):
    move_tcp((start[0], start[1], start[2]))
    move_tcp((end[0], end[1], end[2]))
