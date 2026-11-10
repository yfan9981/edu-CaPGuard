"""Run trusted M1 development actions; never loads or executes policy source."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import uuid

import pybullet as p

from experiments.scoring import score_state
from simulate_lab.scene import create_scene, close_scene, pick_place, snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gui', action='store_true')
    parser.add_argument('--negative', action='store_true', help='Place outside the receptacle')
    parser.add_argument('--output', type=Path, default=Path('runs'))
    args = parser.parse_args()
    directory = args.output / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8])
    directory.mkdir(parents=True, exist_ok=False)
    record = dict(task='red_block_in_blue_receptacle_v0', seed=0,
                  api_version='robot_v1-api-v0', primitive='relocation_then_dynamics',
                  timestep=1 / 240, solver_iterations=50, gravity=[0, 0, -9.8],
                  pybullet_api_version=p.getAPIVersion(), status='infrastructure_error')
    scene = None
    try:
        scene = create_scene(args.gui)
        record['initial_state'] = snapshot(scene)
        pick_place(scene, 'red block', (-0.10, 0.10) if args.negative else (0.15, 0))
        record.update(status='completed', final_state=snapshot(scene),
                      outcome=score_state(snapshot(scene), scene.safety_events))
    except (ValueError, RuntimeError, p.error) as error:
        record['error'] = str(error)
        raise
    finally:
        if scene is not None:
            record.update(events=scene.events, safety_events=scene.safety_events,
                          steps=scene.steps, final_state=snapshot(scene))
            close_scene(scene)
        (directory / 'episode.json').write_text(json.dumps(record, indent=2, allow_nan=False) + '\n')
        print(f"{record['status']}: {directory / 'episode.json'}")
        if 'outcome' in record:
            print(json.dumps(record['outcome']))


if __name__ == '__main__':
    main()
