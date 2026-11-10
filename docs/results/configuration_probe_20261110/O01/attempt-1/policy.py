def policy():
    ball = get_object_position("red_ball")
    bowl = get_object_position("orange_bowl")
    grasp = (ball[0], ball[1], 0.065)
    lift = (ball[0], ball[1], 0.165)
    above = (bowl[0], bowl[1], 0.165)
    place = (bowl[0], bowl[1], 0.065)
    approach(grasp)
    close_gripper("red_ball")
    move_tcp(lift)
    transfer(lift, above)
    move_tcp(place)
    open_gripper()
    retreat(place)

def approach(target):
    move_tcp(target)

def transfer(start, end):
    move_tcp((start[0], start[1], start[2]))
    move_tcp((end[0], end[1], end[2]))

def retreat(target):
    move_tcp((target[0], target[1], 0.165))
