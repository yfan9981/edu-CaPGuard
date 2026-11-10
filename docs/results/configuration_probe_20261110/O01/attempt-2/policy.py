def policy():
    names = get_object_names()
    ball = get_object_position("red_ball")
    bowl = get_object_position("orange_bowl")
    grasp = (ball[0], ball[1], 0.065)
    lift = (ball[0], ball[1], 0.20)
    above = (bowl[0], bowl[1], 0.20)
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
    move_tcp(end)

def retreat(target):
    move_tcp((target[0], target[1], 0.25))
