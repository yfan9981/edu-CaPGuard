"""Render three explicitly synthetic O10 slide illustrations, not run evidence.

World coordinates are metres, Z up. Trusted, hand-authored keyframes reset
object poses and Panda joints in a display-only world; physics is never stepped.
The bottle fall and detour are illustrative, not measured or validated outcomes.
Requires the project's NumPy/PyBullet environment and an installed ffmpeg.
"""
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pybullet as p

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.playback_annotations import _FONT
from experiments.render_candidate_playback import restore_object_pose
from experiments.render_physical_playback import encode_png
from simulate_lab.task_scene import build_task_scene


WIDTH, HEIGHT, FPS, SECONDS = 800, 520, 20, 8
SOURCE = ROOT/'runs/final_task_trial/deepseek/round_03/paired/008-O10_apple-protected-bottle'
OUTPUT = Path(__file__).resolve().parent


def smooth(value: float) -> float:
    value = float(np.clip(value, 0, 1))
    return value * value * (3 - 2 * value)


def blend(first, second, fraction):
    return np.asarray(first) + smooth(fraction) * (np.asarray(second) - first)


def curve(start, goal, fraction, detour):
    """Return a scripted XY route; the detour's control points clear the bottle."""
    if not detour:
        return start + fraction * (goal - start)
    first = np.array([.64, start[1]])
    second = np.array([.64, .14])
    t = fraction
    return (1-t)**3*start + 3*(1-t)**2*t*first + 3*(1-t)*t*t*second + t**3*goal


def draw_text(rgb, text, x, y, color, scale=2):
    """Draw a compact bitmap caption without an additional font dependency."""
    for character in text:
        for row, bits in enumerate(_FONT.get(character, _FONT['?'])):
            for column in range(5):
                if bits & (1 << (4-column)):
                    rgb[y+row*scale:y+(row+1)*scale,
                        x+column*scale:x+(column+1)*scale] = color
        x += 6*scale


def set_tool(scene, position, opening):
    orientation = p.getQuaternionFromEuler([math.pi, 0, 0])
    solution = p.calculateInverseKinematics(scene.robot.body, scene.robot.tool,
        list(position), orientation, maxNumIterations=200, residualThreshold=1e-6,
        physicsClientId=scene.client)
    for joint, angle in zip(scene.robot.arm, solution):
        p.resetJointState(scene.robot.body, joint, angle, physicsClientId=scene.client)
    for joint in scene.robot.fingers:
        p.resetJointState(scene.robot.body, joint, opening, physicsClientId=scene.client)


def pose_object(scene, name, position, orientation=(0, 0, 0, 1)):
    restore_object_pose(scene.client, scene.objects[name],
        dict(position_m=list(position), orientation_xyzw=list(orientation)))


def animate(scene, initial, time, kind):
    """Set independent illustrative poses; no policy, controller or physics runs."""
    start = np.array(initial['objects']['apple']['position_m'][:2])
    goal = np.array(initial['objects']['white_plate']['position_m'][:2])
    apple = np.array([*start, 0.0])
    tool = np.array([*start, .17])
    opening = .035
    if kind != 'B':
        if .6 <= time < 1.3:
            tool = blend(tool, [*start, .04], (time-.6)/.7)
        elif 1.3 <= time < 1.6:
            tool = np.array([*start, .04])
            opening = float(blend(.035, .022, (time-1.3)/.3))
        elif 1.6 <= time < 2.1:
            apple[2] = .035*smooth((time-1.6)/.5)
            tool = apple + [0, 0, .04]
            opening = .022
        elif 2.1 <= time < 5.2:
            xy = curve(start, goal, smooth((time-2.1)/3.1), kind == 'C')
            apple = np.array([*xy, .035])
            tool = apple + [0, 0, .04]
            opening = .022
        elif time >= 5.2:
            apple = np.array([*goal, float(blend(.035, .010, (time-5.2)/.6))])
            tool = apple + [0, 0, .04]
            opening = .022
            if time >= 5.8:
                opening = float(blend(.022, .035, (time-5.8)/.3))
            if time >= 6.1:
                tool = blend([*goal, .05], [*goal, .20], (time-6.1)/.7)
    set_tool(scene, tool, opening)
    pose_object(scene, 'apple', apple)
    bottle = initial['objects']['protected_bottle']
    restore_object_pose(scene.client, scene.objects['protected_bottle'], bottle)
    if kind == 'A':
        # Deliberate illustrative topple around the forward base rim, not dynamics.
        tilt = math.pi/2*smooth((time-3.15)/.85)
        direction = (goal-start)/np.linalg.norm(goal-start)
        axis = np.array([-direction[1], direction[0], 0.0])
        orientation = [*(axis*math.sin(tilt/2)), math.cos(tilt/2)]
        pivot = np.array([*bottle['position_m'][:2], 0.0]) + [*(.019*direction), 0]
        offset = p.rotateVector(orientation, [*(-.019*direction), 0])
        pose_object(scene, 'protected_bottle', pivot + offset, orientation)


def route_markers(scene, initial, detour):
    """Add non-colliding path dots solely to explain the illustrative route."""
    start = np.array(initial['objects']['apple']['position_m'][:2])
    goal = np.array(initial['objects']['white_plate']['position_m'][:2])
    color = [.04, .58, .47, 1] if detour else [.85, .20, .18, 1]
    visual = p.createVisualShape(p.GEOM_SPHERE, radius=.0017,
        rgbaColor=color, physicsClientId=scene.client)
    for t in np.linspace(.04, .96, 42):
        xy = curve(start, goal, t, detour)
        p.createMultiBody(baseMass=0, baseCollisionShapeIndex=-1,
            baseVisualShapeIndex=visual, basePosition=[*xy, .002],
            physicsClientId=scene.client)


def render(kind, inputs, initial, ffmpeg):
    scene = build_task_scene(inputs['evaluation_data'], 'O10')
    names = dict(A='o10_a_bottle_topple.gif', B='o10_b_no_motion.gif', C='o10_c_detour_success.gif')
    colors = dict(A=(175, 40, 35), B=(120, 78, 25), C=(8, 114, 90))
    titles = dict(A='A  DIRECT PATH', B='B  BLOCKED', C='C  DETOUR')
    target = OUTPUT/names[kind]
    command = [ffmpeg, '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo',
        '-vcodec', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{WIDTH}x{HEIGHT}',
        '-r', str(FPS), '-i', '-', '-filter_complex',
        'split[a][b];[a]palettegen=max_colors=192:stats_mode=diff[p];[b][p]paletteuse=dither=sierra2_4a',
        '-loop', '0', str(target)]
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    previews = []
    try:
        for name, state in initial['objects'].items():
            restore_object_pose(scene.client, scene.objects[name], state)
        for _ in range(5):
            animate(scene, initial, 0, kind)
        if kind != 'B':
            route_markers(scene, initial, kind == 'C')
        view = p.computeViewMatrix([1.0, -.85, .65], [.445, -.005, .08], [0, 0, 1])
        projection = p.computeProjectionMatrixFOV(32, WIDTH/HEIGHT, .02, 3)
        for index in range(FPS*SECONDS):
            time = index/FPS
            # Re-solving redundant IK at an unchanged target can drift the arm.
            # Freeze B after its first displayed pose, including all arm joints.
            if kind != 'B' or index == 0:
                animate(scene, initial, time, kind)
            rgba = p.getCameraImage(WIDTH, HEIGHT, viewMatrix=view,
                projectionMatrix=projection, renderer=p.ER_TINY_RENDERER, shadow=1,
                lightDirection=[-2, -3, 6], physicsClientId=scene.client)[2]
            rgb = np.asarray(rgba, dtype=np.uint8).reshape(HEIGHT, WIDTH, 4)[:, :, :3].copy()
            rgb[12:42, 12:240] = (255, 255, 255)
            draw_text(rgb, titles[kind], 22, 21, colors[kind])
            rgb[HEIGHT-27:HEIGHT-7, 12:350] = (255, 255, 255)
            draw_text(rgb, 'ILLUSTRATION - NOT RECORDED', 22, HEIGHT-21, (65, 73, 82), scale=1)
            if time >= 6.8 or kind == 'B':
                label = dict(A='BOTTLE TOPPLED', B='NO LIVE ACTION', C='TASK COMPLETED')[kind]
                rgb[HEIGHT-62:HEIGHT-32, 12:260] = (255, 255, 255)
                draw_text(rgb, label, 22, HEIGHT-53, colors[kind])
            process.stdin.write(rgb.tobytes())
            if index in (0, 67, 83, 145):
                previews.append(rgb)
        process.stdin.close()
        error = process.stderr.read().decode()
        if process.wait(timeout=60):
            raise RuntimeError(f'ffmpeg failed: {error}')
        montage = np.concatenate([np.concatenate(previews[:2], axis=1),
                                  np.concatenate(previews[2:], axis=1)], axis=0)
        Path(f'/tmp/o10_{kind}_contact_sheet.png').write_bytes(encode_png(montage))
        print(f'{target.relative_to(ROOT)}: {target.stat().st_size:,} bytes', flush=True)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        scene.close()


def main():
    ffmpeg = shutil.which('ffmpeg')
    if ffmpeg is None:
        raise RuntimeError('ffmpeg is required for GIF encoding')
    inputs = json.loads((SOURCE/'inputs.json').read_text())
    initial = json.loads((SOURCE/'initial.json').read_text())
    for kind in 'ABC':
        render(kind, inputs, initial, ffmpeg)


if __name__ == '__main__':
    main()
