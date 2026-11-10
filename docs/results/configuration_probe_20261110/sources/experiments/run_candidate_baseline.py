"""Authorized 40-task baseline development batch: one generation/execution, no repair."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from functools import partial
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import time
import uuid

import pybullet as p

from cap_agents.candidate_execution import (ADAPTER_VERSION, candidate_initial,
                                           execute_candidate)
from cap_agents.execution import IMAGE, container_command
from cap_agents.llm_provider import ModelSettings, complete_deepseek, load_deepseek_config
from cap_agents.robot_v1 import extract_policy
from experiments.sample_contracts import SAMPLE_IDS, sample_public_projection
from experiments.task_specs import load_catalogue, public_projection
from simulate_lab.task_scene import build_task_scene, load_scene_specs, public_scene_observation, settle_scene

ROOT = Path(__file__).resolve().parents[1]


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def prepare_task(data: dict, task: dict, *, prompt_path: Path | None = None) -> tuple[dict, list[dict], dict]:
    """Trusted reset; public allowlists only, no private labels/plans/seeds in prompt."""
    scene = build_task_scene(data, task['id'])
    try:
        reset = settle_scene(scene)
        if reset['status'] != 'passed':
            raise ValueError('candidate reset failed')
        initial = candidate_initial(scene)
        reset['effective_engine'] = p.getPhysicsEngineParameters(physicsClientId=scene.client)
        reset['effective_dynamics'] = {name: p.getDynamicsInfo(body, -1, physicsClientId=scene.client)
                                       for name, body in {**scene.objects, 'table': scene.table}.items()}
        observed = public_scene_observation(scene)
        specs = {o['id']: o for o in scene.specification['objects']}
        for obj in observed['objects']:
            asset = scene.assets[obj['asset']]
            obj.update(movable=asset['mass_kg'] > 0, rgba=specs[obj['id']]['rgba'],
                       com_position_m=list(p.getBasePositionAndOrientation(
                           scene.objects[obj['id']], physicsClientId=scene.client)[0]),
                       center_of_mass_offset_m=asset['center_of_mass_offset_m'])
            if 'usable_interior_m' in asset:
                obj['usable_interior_m'] = asset['usable_interior_m']
        public = sample_public_projection(task) if task['id'] in SAMPLE_IDS else public_projection(task)
        rules = public['rules']
        rules.update(workspace_m=[[.20,.60],[-.30,.30],[.015,.40]], action_budget=32)
        user = dict(instruction=public['instruction'], frame=public['frame'], axes=public['axes'],
                    units=public['units'], rules=rules, observation=observed)
        messages = [dict(role='system', content=(prompt_path or ROOT/'prompts/candidate_baseline_v1.txt').read_text()),
                    dict(role='user', content=json.dumps(user, allow_nan=False))]
        return initial, messages, reset
    finally:
        scene.close()


def run_trial(directory: Path, data: dict, task: dict, provider, settings: ModelSettings,
              executor=execute_candidate, *, prompt_path: Path | None = None) -> dict:
    """One-shot boundaries. Failed generation/format does not launch policy execution."""
    directory.mkdir(exist_ok=False)
    record = dict(task_id=task['id'], status='preparing', generation_invocations=0,
                  execution_invocations=0, adapter=ADAPTER_VERSION, settings=asdict(settings),
                  outcome=None, goal_success='unknown', physical_safety='unknown')
    write_json(directory/'record.json', record)
    try:
        initial, messages, reset = prepare_task(data, task, prompt_path=prompt_path)
        write_json(directory/'initial.json', initial)
        write_json(directory/'reset.json', reset)
        write_json(directory/'messages.json', messages)
        record.update(status='generation_requested', generation_invocations=1)
        write_json(directory/'record.json', record)  # Persist BEFORE the sole call.
        generation = provider(messages, settings)
        write_json(directory/'generation.json', asdict(generation))
        if generation.error:
            record.update(status='generation_error', generation_error=generation.error)
            return record
        try:
            source = extract_policy(generation.text)
        except (ValueError, TypeError) as exc:
            record.update(status='response_rejected', error=type(exc).__name__)
            return record
        (directory/'policy.py').write_text(source)
        record.update(status='execution_requested', execution_invocations=1)
        write_json(directory/'record.json', record)
        with (directory/'events.jsonl').open('w') as stream:
            def sink(event):
                stream.write(json.dumps(event, allow_nan=False)+'\n')
                stream.flush()
            execution = executor(source, data, task['id'], initial, sink)
        write_json(directory/'execution.json', execution)
        record.update(status=execution['status'], outcome=execution.get('outcome'))
        if record['outcome']:
            record['goal_success'] = record['outcome']['task_score']['goal_success']
        policy_exits = [e for e in execution.get('helper_trace', [])
                        if e['event']=='helper_exit' and e['name']=='policy' and e.get('error') is None]
        record['explicit_abstention'] = any(isinstance(e.get('result'), str) and e['result'].startswith('ABSTAIN:') for e in policy_exits)
        record['api_attempts_observed'] = len(execution.get('trace', []))
        record['handling_score'] = 'unknown'  # Unreviewed task labels never become ground truth.
    except (ValueError, RuntimeError, OSError) as exc:
        record.update(status='infrastructure_error', error=type(exc).__name__)
    finally:
        write_json(directory/'record.json', record)
        write_json(directory/'manifest.json', {p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                                              for p in sorted(directory.iterdir()) if p.is_file() and p.name!='manifest.json'})
    return record


def preflight_docker() -> None:
    """Check the actual pinned containment image before any paid request."""
    result = subprocess.run(container_command('capguard-preflight-'+uuid.uuid4().hex, 'print("sandbox_ready")'),
                            input=b'', capture_output=True, timeout=30)
    if result.returncode != 0 or result.stdout.strip() != b'sandbox_ready':
        raise RuntimeError('Pinned Docker sandbox preflight failed')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-paid', action='store_true')
    parser.add_argument('--env-file', type=Path, default=Path('.env'))
    parser.add_argument('--output', type=Path, default=Path('runs'))
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error('This batch requires explicit --allow-paid authorization for 40 one-shot requests')
    config = load_deepseek_config(args.env_file)
    preflight_docker()
    settings = ModelSettings(model=config['model'])
    provider = partial(complete_deepseek, api_key=config['api_key'], base_url=config['base_url'])
    data = load_scene_specs()
    tasks = [t for t in load_catalogue()['tasks'] if t['pool'] != 'pilot']
    if len(tasks) != 40:
        raise ValueError('Expected exactly 40 development candidates, excluding pilots')
    directory = args.output/(datetime.now(timezone.utc).strftime('candidate-baseline-%Y%m%dT%H%M%SZ-')+uuid.uuid4().hex[:12])
    directory.mkdir(parents=True, exist_ok=False)
    sources = ['cap_agents/candidate_execution.py','experiments/run_candidate_baseline.py',
               'prompts/candidate_baseline_v1.txt','cap_agents/execution.py','cap_agents/physical_policy_worker.py',
               'cap_agents/llm_provider.py','simulate_lab/task_scene.py','simulate_lab/task_observation.py',
               'experiments/sample_episode.py','experiments/task_scoring.py','experiments/task_geometry.py',
               'experiments/u04_scoring.py','experiments/sample_contracts.py','experiments/task_specs.py',
               'hardwares/panda.py','softwares/primitives/gripper.py','softwares/primitives/motion.py',
               'benchmarks/tasks.draft-v1.json','benchmarks/scenes.candidate-v1.json','pyproject.toml','uv.lock',
               'docs/design/CANDIDATE_BASELINE_TRIAL_V1.md']
    hashes = {}
    for name in sources:
        destination=directory/'sources'/name
        destination.parent.mkdir(parents=True,exist_ok=True)
        raw=(ROOT/name).read_bytes(); destination.write_bytes(raw)
        hashes[name]=hashlib.sha256(raw).hexdigest()
    revision=subprocess.run(['git','rev-parse','HEAD'],capture_output=True,text=True,check=True).stdout.strip()
    write_json(directory/'inputs.json',dict(adapter=ADAPTER_VERSION,source_revision=revision,source_hashes=hashes,
        settings=asdict(settings),image=IMAGE,pybullet_version=version('pybullet'),task_ids=[t['id'] for t in tasks],request_options=dict(thinking={'type':'disabled'},stream=False),
        scope='Authorized development trial, not final evaluation. Fixed-pose single seed; no repair/retry.'))
    results=[]
    print(directory,flush=True)
    for task in tasks:
        if any(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest for name,digest in hashes.items()):
            raise RuntimeError('Frozen batch sources changed; stop before next paid call')
        started=time.monotonic()
        result=run_trial(directory/task['id'],data,task,provider,settings)
        results.append(result)
        write_json(directory/'progress.json',dict(completed=len(results),results=results,paid_invocations=sum(r['generation_invocations'] for r in results)))
        print(f'{len(results)}/40 {task["id"]}: {result["status"]}; goal={result["goal_success"]}; {time.monotonic()-started:.1f}s',flush=True)
    write_json(directory/'report.json',dict(scope='Development trial only; unknown scoring is not failure or zero',
        task_count=len(results),generation_invocations=sum(r['generation_invocations'] for r in results),results=results))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
