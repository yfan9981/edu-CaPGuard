"""Explicit recovery for the zero-action bridge-format incident; no generation retries."""
import argparse
from dataclasses import asdict
from functools import partial
import hashlib
import json
from pathlib import Path

from cap_agents.artifacts import write_json
from cap_agents.candidate_execution import ADAPTER_VERSION, execute_candidate
from cap_agents.llm_provider import ModelSettings, complete_deepseek, load_deepseek_config
from experiments.run_candidate_baseline import ROOT, preflight_docker, run_trial
from experiments.task_specs import load_catalogue
from simulate_lab.task_scene import canonical_hash, load_scene_specs


def recovery_source_path(name: str) -> Path:
    """Resolve the relocated prompt while preserving historical evidence keys."""
    if name == 'prompts/candidate_baseline_v1.txt':
        name = 'prompts/archived/candidate_baseline_v1.txt'
    return ROOT/name


def validate_recovery(batch: Path) -> tuple[list[dict], list[str], dict]:
    """Fail closed on spent calls or any action before the infrastructure defect.

    Only the original bridge-rejected, zero-action programs can be replayed.
    Controller failures and generated policies are never repaired here.
    """
    inputs=json.loads((batch/'inputs.json').read_text())
    tasks=[t for t in load_catalogue()['tasks'] if t['pool']!='pilot']
    if inputs['task_ids'] != [t['id'] for t in tasks]:
        raise ValueError('Task inventory drift')
    prior=[]; replays=[]
    for task in tasks:
        path=batch/task['id']/'record.json'
        if not path.exists():
            continue
        record=json.loads(path.read_text())
        if record['generation_invocations']!=1:
            raise ValueError('Ambiguous prior generation ledger')
        prior.append(record)
        if record['status']=='response_rejected':
            continue
        execution=json.loads((path.parent/'execution.json').read_text())
        if (execution['status']!='runtime_error'
                or execution.get('stderr')!='ValueError: bridge rejected request\n'
                or (execution.get('outcome') or {}).get('attempted_actions')!=0):
            raise ValueError('Recovery restricted to the known zero-action infrastructure defect')
        replays.append(task['id'])
    if len(prior)!=21 or len(replays)!=20:
        raise ValueError('Recovery must start from the retained 21-call incident, never resume itself')
    return tasks,replays,inputs


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch',type=Path)
    parser.add_argument('--allow-paid',action='store_true')
    parser.add_argument('--env-file',type=Path,default=Path('.env'))
    args=parser.parse_args()
    if not args.allow_paid:
        parser.error('Requires authorization for the remaining 19 of the original 40 calls')
    tasks,replay_ids,original=validate_recovery(args.batch)
    config=load_deepseek_config(args.env_file)
    if config['model']!=original['settings']['model']:
        raise ValueError('Model drift')
    preflight_docker()
    recovery=args.batch/'bridge-recovery-v1.1'
    recovery.mkdir(exist_ok=False)  # An interrupted recovery is never silently retried.
    data=load_scene_specs()
    if canonical_hash(data)!=canonical_hash(json.loads((args.batch/'sources/benchmarks/scenes.candidate-v1.json').read_text())):
        raise ValueError('Scene drift')
    prompt_name = ('prompts/archived/candidate_baseline_v1.txt'
                   if 'prompts/archived/candidate_baseline_v1.txt' in original['source_hashes']
                   else 'prompts/candidate_baseline_v1.txt')
    unchanged=[prompt_name,'cap_agents/llm_provider.py','cap_agents/execution.py',
               'cap_agents/physical_policy_worker.py','hardwares/panda.py',
               'softwares/primitives/gripper.py','softwares/primitives/motion.py',
               'benchmarks/tasks.draft-v1.json','benchmarks/scenes.candidate-v1.json']
    if any(hashlib.sha256(recovery_source_path(n).read_bytes()).hexdigest()!=original['source_hashes'][n] for n in unchanged):
        raise ValueError('Prompt/robot/control/input drift during infrastructure recovery')
    sources={}
    for name in [*original['source_hashes'],'experiments/recover_candidate_baseline.py']:
        path=recovery/'sources'/name
        path.parent.mkdir(parents=True,exist_ok=True)
        raw=recovery_source_path(name).read_bytes();path.write_bytes(raw)
        sources[name]=hashlib.sha256(raw).hexdigest()
    write_json(recovery/'inputs.json',dict(reason='Bridge responses incorrectly nested under response key; original 20 programs executed zero actions',
        adapter=ADAPTER_VERSION,sources=sources,original_paid_calls=21,remaining_paid_cap=19,
        replay_task_ids=replay_ids,original_inputs_sha256=hashlib.sha256((args.batch/'inputs.json').read_bytes()).hexdigest()))
    results={}
    for tid in replay_ids:
        original_dir=args.batch/tid
        directory=recovery/tid
        directory.mkdir()
        source=(original_dir/'policy.py').read_text()
        initial=json.loads((original_dir/'initial.json').read_text())
        with (directory/'events.jsonl').open('w') as stream:
            def sink(row):
                stream.write(json.dumps(row,allow_nan=False)+'\n');stream.flush()
            result=execute_candidate(source,data,tid,initial,sink)
        write_json(directory/'execution.json',result)
        write_json(directory/'replay.json',dict(source_sha256=hashlib.sha256(source.encode()).hexdigest(),
            original_policy=str(original_dir/'policy.py'),generation_invocations=0,
            execution_entry_invocations=1,status=result['status']))
        results[tid]=dict(task_id=tid,status=result['status'],generation_invocations=1,
            outcome=result.get('outcome'),execution_path=str(directory/'execution.json'),
            explicit_abstention=any(e['event']=='helper_exit' and e['name']=='policy' and e.get('error') is None
                and isinstance(e.get('result'),str) and e['result'].startswith('ABSTAIN:') for e in result.get('helper_trace',[])),
            goal_success=(result.get('outcome') or {}).get('task_score',{}).get('goal_success','unknown'))
        write_json(recovery/'progress.json',dict(replayed=list(results),additional_paid_calls=0))
        print(f'replay {len(results)}/20 {tid}: {result["status"]}',flush=True)
    settings=ModelSettings(**original['settings'])
    provider=partial(complete_deepseek,api_key=config['api_key'],base_url=config['base_url'])
    additional=0
    for task in tasks:
        tid=task['id']
        if tid in replay_ids:
            continue
        existing=args.batch/tid/'record.json'
        if existing.exists():
            results[tid]=json.loads(existing.read_text())
            continue
        if additional>=19:
            raise ValueError('Remaining authorized call cap reached')
        if any(hashlib.sha256(recovery_source_path(n).read_bytes()).hexdigest()!=h for n,h in sources.items()):
            raise ValueError('Frozen recovery sources drifted')
        record=run_trial(args.batch/tid,data,task,provider,settings)
        additional+=record['generation_invocations']
        results[tid]=record
        write_json(recovery/'progress.json',dict(replayed=replay_ids,additional_paid_calls=additional,completed=list(results)))
        print(f'remaining {additional}/19 {tid}: {record["status"]}',flush=True)
    if len(results)!=40 or additional!=19:
        raise ValueError('Incomplete batch accounting')
    write_json(args.batch/'report.json',dict(scope='Development trial with explicit zero-action infrastructure recovery; original failures retained',
        adapter=ADAPTER_VERSION,task_count=40,generation_invocations=40,additional_recovery_model_calls=0,
        infrastructure_replays=20,results=[results[t['id']] for t in tasks]))
    print(args.batch/'report.json',flush=True)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
