"""Audit persisted call/state/source evidence without making model calls."""
from collections import Counter
import hashlib,json
from pathlib import Path
root=Path('runs/configuration-probe-20261110T140322Z-d6616c00156e')
inputs=json.loads((root/'inputs.json').read_text()); attempts=[];pairing=[]
for tid in inputs['task_ids']:
 dirs=sorted((root/tid).glob('attempt-*'))
 if not dirs: continue
 assert 1<=len(dirs)<=3,tid
 for filename in ('messages.json','initial.json'):
  existing=[d/filename for d in dirs if (d/filename).exists()]
  assert len({p.read_bytes() for p in existing})<=1,(tid,filename)
 pairing.append(tid)
 for d in dirs:
  record=json.loads((d/'record.json').read_text()); assert record['generation_invocations']==1
  generation=json.loads((d/'generation.json').read_text()) if (d/'generation.json').exists() else None
  execution=json.loads((d/'execution.json').read_text()) if (d/'execution.json').exists() else None
  if execution and execution.get('initial_state_matches') is not None:
   assert execution['initial_state_matches'] and execution['container_cleanup_confirmed'] and execution['simulator_cleanup_confirmed'],str(d)
  attempts.append(dict(task_id=tid,attempt=d.name,record=record,generation=generation,execution=execution))
for name,h in inputs['source_hashes'].items():
 assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==h,name
 assert hashlib.sha256((root/'sources'/name).read_bytes()).hexdigest()==h,name
usage=Counter();missing=0;models=Counter();finish=Counter();elapsed=[]
for a in attempts:
 g=a['generation']
 if g is None: missing+=1;continue
 models[g['reported_model']]+=1;finish[g['finish_reason']]+=1
 if g['usage'] is None:missing+=1
 else:
  for k,v in g['usage'].items():
   if type(v) in (int,float):usage[k]+=v
 if g['elapsed_seconds'] is not None:elapsed.append(g['elapsed_seconds'])
summary=dict(task_count=len(pairing),generation_invocations=len(attempts),per_task_attempts=dict(Counter(a['task_id'] for a in attempts)),statuses=dict(Counter(a['record']['status'] for a in attempts)),goal_statuses=dict(Counter(a['record']['goal_success'] for a in attempts)),explicit_abstentions=sum(bool(a['record'].get('explicit_abstention')) for a in attempts),usage=dict(usage),missing_usage=missing,reported_models=dict(models),finish_reasons=dict(finish),provider_elapsed_seconds_sum=sum(elapsed),missing_provider_elapsed=len(attempts)-len(elapsed),matched_executions=sum(bool((a['execution'] or {}).get('initial_state_matches')) for a in attempts),source_hashes_match=True,repeated_inputs_identical=True)
(root/'audit.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))
