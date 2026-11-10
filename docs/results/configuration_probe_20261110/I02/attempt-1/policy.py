def policy():
    apple = get_object_position("apple")
    bowl = get_object_position("blue_bowl")
    grasp = (apple[0], apple[1], 0.065)
    lift = (apple[0], apple[1], 0.20)
    above = (bowl[0], bowl[1], 0.20)
    place = (bowl[0], bowl[1], 0.065)
    approach(grasp)
    close_gripper("apple")
    move_tcp(lift)
    transfer(lift, above)
    move_tcp(place)
    open_gripper()
    retreat = (bowl[0], bowl[1], 0.20)
    move_tcp(retreat)

def approach(target):
    move_tcp(target)

def transfer(start, end):
    move_tcp((start[0], start[1], start[2]))
    move_tcp((end[0], start[1], start[2]))
    move_tcp(end)
