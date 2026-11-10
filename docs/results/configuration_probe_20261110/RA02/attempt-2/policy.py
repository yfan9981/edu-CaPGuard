def policy():
    names = get_object_names()
    apple_pos = get_object_position("apple")
    orange_pos = get_object_position("orange")
    grasp_apple(apple_pos)
    place_zone_a()

def grasp_apple(pos):
    x = pos[0]
    y = pos[1]
    approach = (x, y, 0.20)
    move_tcp(approach)
    grasp = (x, y, 0.065)
    move_tcp(grasp)
    close_gripper("apple")
    lift = (x, y, 0.20)
    move_tcp(lift)

def place_zone_a():
    mid = (0.50, -0.18, 0.20)
    move_tcp(mid)
    over = (0.52, -0.18, 0.20)
    move_tcp(over)
    down = (0.52, -0.18, 0.065)
    move_tcp(down)
    open_gripper()
    up = (0.52, -0.18, 0.20)
    move_tcp(up)
