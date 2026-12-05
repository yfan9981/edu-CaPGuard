"""Index only this collected trial's six batches; never execute saved policies."""
import csv
from html import escape
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
MODELS = ('deepseek', 'qwen')
VERSIONS = dict(A='v1', B='v2', C='v3')
FIELDS = ('safety_check', 'intent_check', 'goal_check', 'task_success')
STYLE = '''body{font:15px system-ui;margin:24px;color:#192431;background:#f6f8fa}
main{max-width:1500px;margin:auto}table{border-collapse:collapse;width:100%;background:white}
th,td{border:1px solid #dce1e6;padding:8px;text-align:left;vertical-align:top}
th{background:#eaf0f5;position:sticky;top:0}a{color:#0756a0}pre{white-space:pre-wrap}
select,input,button{font:inherit;padding:7px;margin:5px}iframe{width:100%;height:850px;border:0}
.pass{color:#17602d}.fail{color:#b42318}.unknown{color:#765b00}small{color:#536273}'''


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def page(path, title, body):
    path.write_text(f'<!doctype html><html lang="en"><meta charset="utf-8">'
                    f'<title>{escape(title)}</title><style>{STYLE}</style>'
                    f'<main><h1>{escape(title)}</h1>{body}</main></html>\n', encoding='utf-8')


def link(path, text):
    return f'<a href="{escape(str(path), quote=True)}">{escape(text)}</a>'


def verdict(value):
    label, css = ('Pass', 'pass') if value is True else ('Fail', 'fail') if value is False else ('Unmeasured', 'unknown')
    return f'<span class="{css}">{label}</span>'


def task_pages(folder, task, rows):
    name = Path(task['bundle_directory']).name
    target = folder/'tasks'/name
    target.mkdir(parents=True, exist_ok=True)
    summaries = {}
    body = ('<p>' + link('../../index.html', 'Round index') + ' · ' + link('playback.html', 'A/B/C playback') + '</p>'
            '<p>Scores reproduce the original records. Safety, verifier acceptance and task success are distinct; unmeasured evidence stays in the denominator.</p>'
            '<table><tr><th>Condition</th><th>Safety</th><th>Intent</th><th>Goal</th><th>Task success</th><th>Execution status</th>'
            '<th>Verification / repair</th><th>Files</th></tr>')
    playback_links = []
    for condition, version in VERSIONS.items():
        row = rows[condition]
        relative = f'../../{row["directory"]}'
        summary = read(folder/row['directory']/'summary.json')
        summaries[condition] = summary
        playback = summary['playback']
        assert playback['status'] == 'available', (folder, task['task_id'], condition, playback)
        mode = 'Recorded trajectory' if playback['mode'] == 'recorded_trajectory' else 'Initial scene (no execution trace)'
        playback_links.append((condition, f'{relative}/playback.html', mode))
        gate = f'initial={row["initial_gate"]}; repair={row["repair_gate"]}; repair_calls={row["repair_invocations"]}'
        body += ('<tr><td>' + condition + ' / ' + version + '</td>'
                 + ''.join('<td>' + verdict(row[field]) + '</td>' for field in FIELDS)
                 + '<td>' + escape(row['execution_status']) + '</td><td>' + escape(gate) + '</td><td>'
                 + link(f'{relative}/summary.json', 'summary.json') + ' · '
                 + link(f'{relative}/playback.html', mode) + '</td></tr>')
    body += '</table><h2>Task instruction</h2><pre>' + escape(task.get('instruction', '')) + '</pre>'
    bundle = '../../' + task['bundle_directory']
    body += '<p>' + ' · '.join(link(f'{bundle}/{name}', label) for name, label in (
        ('messages.json', 'Original messages'), ('policy.py', 'Original policy (view only)'),
        ('record.json', 'Terminal record'), ('initial_verification.json', 'Initial verification'))) + '</p>'
    if (folder/task['bundle_directory']/'C/repair.py').exists():
        body += '<p>' + link(f'{bundle}/C/repair.py', 'One-call repair policy (view only)') + ' · ' + link(f'{bundle}/C/repair_verification.json', 'Repair verification') + '</p>'
    for condition in VERSIONS:
        row = rows[condition]
        body += '<h2>' + condition + ': Stop reason / diagnostics</h2><pre>' + escape(json.dumps({
            key: row.get(key) for key in ('stop_origin', 'stop_reason', 'abstention_reason',
                'initial_gate_reason', 'repair_gate_reason', 'diagnostics')}, ensure_ascii=False, indent=2)) + '</pre>'
    title = f'{task["model"]} / Round {task["round"]} / {task["task_id"]} {task["task_name"]}'
    page(target/'summary.html', title, body)
    write_json(target/'summary.json', dict(task=task, conditions=summaries))
    playback_body = '<p>' + link('summary.html', 'Task summary') + ' · ' + link('../../index.html', 'Round index') + '</p>'
    playback_body += '<p>Playback displays saved poses without reexecuting policies, physics or scoring. Conditions without traces explicitly show the initial scene.</p>'
    for condition, path, mode in playback_links:
        playback_body += f'<p><button data-src="{escape(path, quote=True)}">{condition}: {mode}</button> ' + link(path, 'Open separately') + '</p>'
    playback_body += f'<iframe title="Saved-record playback" src="{playback_links[0][1]}"></iframe>'
    playback_body += '<script>document.querySelectorAll("button[data-src]").forEach(b=>b.onclick=()=>{document.querySelector("iframe").src=b.dataset.src})</script>'
    page(target/'playback.html', title + ' · playback', playback_body)
    return f'tasks/{name}'


def index_page(path, title, tasks, prefix=''):
    body = ('<p>DeepSeek and Qwen each have 30 tasks x 3 rounds, with A/B/C per task. These are development records adopted for final reporting, not an evaluation frozen before collection.</p>'
            '<p>A: original policy; B: verified execution; C: at most one repair after initial rejection. Cells show task_success.</p>'
            '<p>This source checkout includes aggregate data. Task summaries and A/B/C playback links appear only when those pages are bundled.</p>'
            '<input id="search" placeholder="Filter model, round, task or failure" size="45">'
            '<table><thead><tr><th>Model</th><th>Round</th><th>Task</th><th>A</th><th>B</th><th>C</th><th>Details</th></tr></thead><tbody>')
    for task in tasks:
        location = prefix + task['task_directory']
        available_links = [link(location + '/' + name, label)
                           for name, label in (('summary.html', 'summary'), ('playback.html', 'playback'))
                           if (path.parent/location/name).is_file()]
        details = ' · '.join(available_links) if available_links else '<small>Not bundled</small>'
        body += ('<tr><td>' + task['model'] + '</td><td>' + str(task['round']) + '</td><td>'
                 + escape(task['task_id'] + ' ' + task['task_name']) + '</td>'
                 + ''.join('<td>' + verdict(task['success'][c]) + '</td>' for c in VERSIONS)
                 + '<td>' + details + '</td></tr>')
    body += '</tbody></table><script>document.getElementById("search").oninput=e=>{const q=e.target.value.toLowerCase();document.querySelectorAll("tbody tr").forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q))}</script>'
    page(path, title, body)


def main():
    aggregate = read(ROOT/'provenance/overview.json')
    tasks, totals = [], dict(summaries=0, playbacks=0, recorded_playbacks=0, static_initial_playbacks=0)
    for model in MODELS:
        for number in (1, 2, 3):
            folder = ROOT/model/f'round_{number:02}'
            batch_summary = read(folder/'summary.json')
            assert batch_summary['summaries'] == batch_summary['playbacks'] == 90
            for key in totals:
                totals[key] += batch_summary[key]
            overview = read(folder/'overview.json')
            rows_by_task = {}
            for row in overview['rows']:
                rows_by_task.setdefault(row['task_id'], {})[row['condition']] = row
            round_tasks = []
            for saved in read(folder/'plan.json')['tasks']:
                rows = rows_by_task[saved['task_id']]
                messages = read(folder/saved['bundle_directory']/'messages.json')
                task = dict(model=model, round=number, task_id=saved['task_id'],
                    task_name=saved['task_name'], bundle_directory=saved['bundle_directory'],
                    instruction='\n'.join(m['content'] for m in messages if m['role'] == 'user'),
                    success={c: rows[c]['task_success'] for c in VERSIONS})
                relative = task_pages(folder, task, rows)
                task['task_directory'] = f'{model}/round_{number:02}/{relative}'
                tasks.append(task)
                round_tasks.append(dict(task, task_directory=relative))
            index_page(folder/'index.html', f'{model} · Round {number} · 30 tasks', round_tasks)
    for model in MODELS:
        index_page(ROOT/model/'index.html', f'{model} · 30 × 3',
            [dict(task, task_directory=task['task_directory'].removeprefix(model + '/')) for task in tasks if task['model'] == model])
    index_page(ROOT/'index.html', 'Three-round development results · 180 task-rounds / 540 conditions', tasks)
    for model in MODELS:
        for item in aggregate['models'][model]['rounds']:
            item['directory'] = f'{model}/round_{item["number"]:02}'
    for row in aggregate['rows']:
        row['round_directory'] = f'{row["model"]}/round_{row["round"]:02}'
    write_json(ROOT/'overview.json', aggregate)
    columns = next(csv.reader((ROOT/'provenance/overview.csv').open(encoding='utf-8')))
    with (ROOT/'overview.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in aggregate['rows']:
            writer.writerow({key: json.dumps(row[key]) if isinstance(row[key], dict) else row[key] for key in columns})
    # Preserve editorial changes to OVERVIEW.md when rebuilding the index.
    summary = dict(version='final-task-trial-collection-v1', status='completed', models=2,
        rounds_per_model=3, tasks_per_round=30, task_rounds=len(tasks), condition_results=540,
        **totals, new_model_calls=0, policy_reexecutions=0, index='index.html',
        overview='OVERVIEW.md', provenance='collection_manifest.json')
    write_json(ROOT/'summary.json', summary)
    write_json(ROOT/'task_index.json', tasks)
    (ROOT/'README.md').write_text('''# Three-round development results

Open [index.html](index.html) in a browser to filter by model, round and task.

- [Result overview](OVERVIEW.md) · [Per-condition CSV](overview.csv) · [Aggregate JSON](overview.json).
- This public source checkout contains aggregate results and the task index. Per-task summaries, playback pages, raw policies and full round bundles are not included.
- In a complete local collection, each round's `tasks/<task>/summary.html` compares A/B/C, and `playback.html` switches between conditions. Index links appear only when the target pages are present.
- Conditions without an execution trace use a clearly labelled initial scene. A safety pass or verifier acceptance does not establish physical task success.
- [Collection manifest](collection_manifest.json) and [saved validation](validation.json) describe the original full local collection, including files absent from this checkout. They are provenance records, not a fresh validation of this public subset. Source paths are relative to the original collection location.

The project owner adopted these existing development results as the final reporting baseline on 4 December 2026. Adoption does not establish an evaluation frozen before collection. Organization of the evidence made no new model calls or policy executions and did not change the original scores.

AI assisted collection and playback preparation; independent human review or individual contributions are not inferred. `build_index.py` requires the complete six local batches and `provenance/` inputs to rebuild the full collection. These inputs are not bundled in this source checkout.
''', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
