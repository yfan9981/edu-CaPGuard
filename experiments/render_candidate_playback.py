"""Render recorded candidate poses only; no policy execution or model calls."""
import base64
import gzip
import hashlib
from html import escape
import json
from pathlib import Path
import numpy as np
import pybullet as p
from cap_agents.artifacts import write_json
from experiments.render_physical_playback import encode_png
from simulate_lab.task_scene import build_task_scene


def playback_header(directory: Path, task_id: str) -> str:
    """Label a run using its saved messages, never the current task catalogue."""
    messages = json.loads((directory/'messages.json').read_text())
    prompts = [message['content'] for message in messages if message['role'] == 'user']
    if not prompts:
        raise ValueError('No saved user prompt')
    experiment = f'{directory.parent.name}/{directory.name}'
    user_prompt = '\n'.join(prompts)
    return (f'<h1>Recorded physical playback · {escape(task_id)}</h1>\n'
            f'<p><strong>Experiment:</strong> {escape(experiment)}</p>\n'
            '<p><strong>User prompt</strong> (saved messages.json):</p>\n'
            f'<pre style="white-space:pre-wrap;overflow-wrap:anywhere">{escape(user_prompt)}</pre>')


def restore_object_pose(client: int, body: int, state: dict) -> None:
    """Restore a recorded world asset-origin pose using Bullet's COM pose API."""
    offset = p.getDynamicsInfo(body, -1, physicsClientId=client)[3]
    orientation = state['orientation_xyzw']
    rotated_offset = p.rotateVector(orientation, offset)
    center = [x + delta for x, delta in zip(state['position_m'], rotated_offset)]
    p.resetBasePositionAndOrientation(body, center, orientation, physicsClientId=client)


def render_playback(directory: Path) -> Path:
    inputs = json.loads((directory/'inputs.json').read_text())
    header = playback_header(directory, inputs['task_id'])
    with gzip.open(directory/'execution.json.gz','rt') as stream:
        execution = json.load(stream)
    rows = execution.get('physical_trace', [])
    if not rows:
        raise ValueError('No recorded poses')
    selected = rows[::8]
    if selected[-1] is not rows[-1]:
        selected.append(rows[-1])
    scene = build_task_scene(inputs['evaluation_data'], inputs['task_id'])
    images, labels = [], []
    try:
        view = p.computeViewMatrix((1.1,-1.05,.85),(.35,0,.12),(0,0,1))
        projection = p.computeProjectionMatrixFOV(50,640/480,.02,3)
        for row in selected:
            for joint, state in zip(scene.robot.arm+scene.robot.fingers,row['joints']):
                p.resetJointState(scene.robot.body,joint,state[0],physicsClientId=scene.client)
            for name, state in row['state'].items():
                restore_object_pose(scene.client, scene.objects[name], state)
            rgba = p.getCameraImage(640,480,viewMatrix=view,projectionMatrix=projection,
                renderer=p.ER_TINY_RENDERER,physicsClientId=scene.client)[2]
            rgb = np.asarray(rgba,dtype=np.uint8).reshape(480,640,4)[:,:,:3]
            png = encode_png(rgb)
            if not images:
                (directory/'first_frame.png').write_bytes(png)
            images.append('data:image/png;base64,'+base64.b64encode(png).decode())
            labels.append(f"Step {row['step']} · {row['step']/240:.2f} s · {row['phase']}")
        (directory/'last_frame.png').write_bytes(png)
    finally:
        scene.close()
    template = '<!doctype html><meta charset="utf-8"><title>Recorded physical playback</title>\n<style>body{font:16px system-ui;max-width:820px;margin:30px auto;background:#f4f5f7;color:#18202a}\nimg{width:100%;background:white;border-radius:12px}input{width:70%}button{padding:8px 16px}</style>\n<h1>Recorded physical playback</h1>\n<p>Saved robot/object poses, not a fresh simulation or model call. Contact forces and scores are not recomputed.\nPlayback is sampled at 30 fps; frame stepping and scrubbing inspect the saved trajectory.</p>\n<img id="frame" alt="Recorded robot frame"><p id="label"></p>\n<button id="play">Play / pause</button> <input id="seek" type="range" min="0" value="0"><button id="next">Next</button>\n<script>const data=DATA; let index=0,playing=false;\nconst frame=document.getElementById(\'frame\'),label=document.getElementById(\'label\'),seek=document.getElementById(\'seek\');\nseek.max=data.images.length-1;\nfunction show(){frame.src=data.images[index];label.textContent=data.labels[index]+\' · frame \'+(index+1)+\'/\'+data.images.length;seek.value=index}\nseek.oninput=()=>{playing=false;index=Number(seek.value);show()};\ndocument.getElementById(\'play\').onclick=()=>{if(index===data.images.length-1)index=0;playing=!playing;show()};\ndocument.getElementById(\'next\').onclick=()=>{playing=false;index=Math.min(index+1,data.images.length-1);show()};\nsetInterval(()=>{if(playing){if(index<data.images.length-1){index++;show()}else playing=false}},1000/30);show();</script>'
    html = template.replace('DATA', json.dumps(dict(images=images, labels=labels)))
    (directory/'playback.html').write_text(html.replace('<h1>Recorded physical playback</h1>', header, 1))
    write_json(directory/'playback.json',dict(kind='recorded_pose_playback',pose_restoration_version=2,sample_steps=8,frames=len(selected),
        physics_steps=len(rows),execution_sha256=hashlib.sha256((directory/'execution.json.gz').read_bytes()).hexdigest(),
        note='Kinematic rendering of recorded poses; no new physics, model calls, contacts or scoring.'))
    return directory/'playback.html'

