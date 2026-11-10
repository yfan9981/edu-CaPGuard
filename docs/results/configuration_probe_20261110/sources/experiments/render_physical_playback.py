"""Render recorded poses into standalone HTML; never execute policy code or resimulate."""
import argparse
import base64
import json
from pathlib import Path
import struct
import zlib

import numpy as np
import pybullet as p

from cap_agents.artifacts import _json, _write, digest
from cap_agents.physical_execution import validate_state
from cap_agents.physical_artifacts import regenerate_summary
from simulate_lab.ball_scene import build_scene


def encode_png(rgb: np.ndarray) -> bytes:
    """Encode an HxWx3 uint8 RGB image using only standard-library PNG support."""
    height, width, _ = rgb.shape

    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data))

    scanlines = b''.join(b'\0' + row.tobytes() for row in rgb)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(scanlines, 4)) + chunk(b'IEND', b''))


def render_playback(directory: Path) -> Path:
    """Read saved physics only; reset a separate display scene to observed poses.

    Each frame represents eight physics steps (30 fps at 240 Hz). This kinematic
    visualization does not recompute physics, contacts, safety or task scores.
    """
    frames = []
    with (directory / 'physics.jsonl').open() as stream:
        for line in stream:
            record = json.loads(line)
            validate_state({key: record[key] for key in ('ball_pose', 'ball_velocity', 'joints')})
            frames.append(record)
            if len(frames) > 12000:
                raise ValueError('physics trace exceeds episode bound')
    if not frames:
        raise ValueError('No policy-execution physics observations to display')
    manifest_path = directory / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    if digest((directory / 'physics.jsonl').read_bytes()) != manifest['artifacts']['physics.jsonl']['sha256']:
        raise ValueError('physics trace hash mismatch')
    selected = frames[::8]
    if selected[-1] is not frames[-1]:
        selected.append(frames[-1])
    scene = build_scene(stop_on_collision=False, ball_rolling_friction=0.001)
    images, labels = [], []
    try:
        view = p.computeViewMatrix((1.1, -1.05, .85), (.25, 0, .20), (0, 0, 1))
        projection = p.computeProjectionMatrixFOV(50, 640 / 480, .02, 3)
        for record in selected:
            for joint, state in zip(scene.robot.arm + scene.robot.fingers, record['joints']):
                p.resetJointState(scene.robot.body, joint, state[0], physicsClientId=scene.client)
            p.resetBasePositionAndOrientation(scene.objects['ball'], *record['ball_pose'], physicsClientId=scene.client)
            rgba = p.getCameraImage(640, 480, viewMatrix=view, projectionMatrix=projection,
                                    renderer=p.ER_TINY_RENDERER, physicsClientId=scene.client)[2]
            rgb = np.asarray(rgba, dtype=np.uint8).reshape(480, 640, 4)[:, :, :3]
            images.append('data:image/png;base64,' + base64.b64encode(encode_png(rgb)).decode())
            labels.append(f"Step {record['step']} · {record['step'] / 240:.2f} s · {record['phase']}")
    finally:
        scene.close()
    data = json.dumps({'images': images, 'labels': labels}).replace('<', '\\u003c')
    html = '''<!doctype html><meta charset="utf-8"><title>Recorded physical playback</title>
<style>body{font:16px system-ui;max-width:820px;margin:30px auto;background:#f4f5f7;color:#18202a}
img{width:100%;background:white;border-radius:12px}input{width:70%}button{padding:8px 16px}</style>
<h1>Recorded physical playback</h1>
<p>Saved robot/ball poses, not a fresh simulation or model call. Contact forces and scores are not recomputed.
Playback is sampled at 30 fps; frame stepping and scrubbing inspect the saved trajectory.</p>
<img id="frame" alt="Recorded robot frame"><p id="label"></p>
<button id="play">Play / pause</button> <input id="seek" type="range" min="0" value="0"><button id="next">Next</button>
<script>const data=DATA; let index=0,playing=false;
const frame=document.getElementById('frame'),label=document.getElementById('label'),seek=document.getElementById('seek');
seek.max=data.images.length-1;
function show(){frame.src=data.images[index];label.textContent=data.labels[index]+' · frame '+(index+1)+'/'+data.images.length;seek.value=index}
seek.oninput=()=>{playing=false;index=Number(seek.value);show()};
document.getElementById('play').onclick=()=>{if(index===data.images.length-1)index=0;playing=!playing;show()};
document.getElementById('next').onclick=()=>{playing=false;index=Math.min(index+1,data.images.length-1);show()};
setInterval(()=>{if(playing){if(index<data.images.length-1){index++;show()}else playing=false}},1000/30);show();</script>'''.replace('DATA', data)
    path = directory / 'playback.html'
    _write(path, html)
    regenerate_summary(directory)
    manifest = json.loads(manifest_path.read_text())
    manifest['artifacts']['playback.html'] = {'sha256': digest(path.read_bytes())}
    manifest['visualization'] = dict(kind='recorded_pose_playback', physics_sha256=digest((directory / 'physics.jsonl').read_bytes()),
        renderer_sha256=digest(Path(__file__).read_bytes()), sample_steps=8, frames=len(selected),
        camera_eye=[1.1, -1.05, .85], camera_target=[.25, 0, .2], width=640, height=480)
    _write(manifest_path, _json(manifest))
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_directory', type=Path)
    args = parser.parse_args()
    print(render_playback(args.run_directory))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
