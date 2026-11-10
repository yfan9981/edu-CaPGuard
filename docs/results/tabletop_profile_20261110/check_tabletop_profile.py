"""Offline saved-policy check of one fixed tabletop profile; no provider import."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import uuid

from cap_agents.candidate_execution import execute_candidate
from simulate_lab.task_scene import load_scene_specs

ROOT=Path(__file__).resolve().parents[1]
BATCH=ROOT/'runs/candidate-baseline-20261110T130752Z-78e1913e211f'


def main() -> None:
    output=ROOT/'runs'/(datetime.now(timezone.utc).strftime('tabletop-profile-%Y%m%dT%H%M%SZ-')+uuid.uuid4().hex[:12])
    output.mkdir()
    data=load_scene_specs()
    results=[]
    sources=['softwares/primitives/tabletop_motion.py','cap_agents/candidate_execution.py',
             'hardwares/panda.py','softwares/primitives/motion.py','softwares/primitives/gripper.py']
    for name in sources:
        destination=output/'sources'/name;destination.parent.mkdir(parents=True,exist_ok=True)
        destination.write_bytes((ROOT/name).read_bytes())
    for tid in ('O01','O02','O05','B03'):
        directory=output/tid;directory.mkdir()
        source=(BATCH/tid/'policy.py').read_text()
        initial=json.loads((BATCH/tid/'initial.json').read_text())
        with (directory/'events.jsonl').open('w') as stream:
            def sink(event):
                stream.write(json.dumps(event,allow_nan=False)+'\n');stream.flush()
            execution=execute_candidate(source,data,tid,initial,sink,motion_profile='tabletop-v4')
        (directory/'execution.json').write_text(json.dumps(execution,indent=2)+'\n')
        result=dict(task_id=tid,status=execution['status'],error=execution.get('error'),
                    outcome=execution.get('outcome'),initial_state_matches=execution.get('initial_state_matches'),
                    container_cleanup_confirmed=execution.get('container_cleanup_confirmed'),
                    simulator_cleanup_confirmed=execution.get('simulator_cleanup_confirmed'),
                    source_sha256=hashlib.sha256(source.encode()).hexdigest(),
                    events=execution.get('events',[]))
        results.append(result)
        (output/'report.json').write_text(json.dumps(dict(profile='tabletop-v4',model_calls=0,results=results),indent=2)+'\n')
        print(tid,execution['status'],execution.get('error'),flush=True)
    print(output,flush=True)


if __name__=='__main__':
    main()
