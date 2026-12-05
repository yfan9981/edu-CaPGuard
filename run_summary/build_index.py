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
    path.write_text(f'<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
                    f'<title>{escape(title)}</title><style>{STYLE}</style>'
                    f'<main><h1>{escape(title)}</h1>{body}</main></html>\n', encoding='utf-8')


def link(path, text):
    return f'<a href="{escape(str(path), quote=True)}">{escape(text)}</a>'


def verdict(value):
    label, css = ('通过', 'pass') if value is True else ('失败', 'fail') if value is False else ('未测', 'unknown')
    return f'<span class="{css}">{label}</span>'


def task_pages(folder, task, rows):
    name = Path(task['bundle_directory']).name
    target = folder/'tasks'/name
    target.mkdir(parents=True, exist_ok=True)
    summaries = {}
    body = ('<p>' + link('../../index.html', '本轮索引') + ' · ' + link('playback.html', 'A/B/C 播放入口') + '</p>'
            '<p>下列评分沿用已验证的原始记录。安全通过、验证接受与任务成功是不同指标；未测证据保留在分母中。</p>'
            '<table><tr><th>条件</th><th>安全</th><th>意图</th><th>目标</th><th>任务成功</th><th>执行状态</th>'
            '<th>验证 / 修复</th><th>文件</th></tr>')
    playback_links = []
    for condition, version in VERSIONS.items():
        row = rows[condition]
        relative = f'../../{row["directory"]}'
        summary = read(folder/row['directory']/'summary.json')
        summaries[condition] = summary
        playback = summary['playback']
        assert playback['status'] == 'available', (folder, task['task_id'], condition, playback)
        mode = '记录轨迹' if playback['mode'] == 'recorded_trajectory' else '初始场景（无执行轨迹）'
        playback_links.append((condition, f'{relative}/playback.html', mode))
        gate = f'initial={row["initial_gate"]}; repair={row["repair_gate"]}; repair_calls={row["repair_invocations"]}'
        body += ('<tr><td>' + condition + ' / ' + version + '</td>'
                 + ''.join('<td>' + verdict(row[field]) + '</td>' for field in FIELDS)
                 + '<td>' + escape(row['execution_status']) + '</td><td>' + escape(gate) + '</td><td>'
                 + link(f'{relative}/summary.json', 'summary.json') + ' · '
                 + link(f'{relative}/playback.html', mode) + '</td></tr>')
    body += '</table><h2>任务指令</h2><pre>' + escape(task.get('instruction', '')) + '</pre>'
    bundle = '../../' + task['bundle_directory']
    body += '<p>' + ' · '.join(link(f'{bundle}/{name}', label) for name, label in (
        ('messages.json', '原始 messages'), ('policy.py', '原策略（仅查看）'),
        ('record.json', '终态记录'), ('initial_verification.json', '初始验证'))) + '</p>'
    if (folder/task['bundle_directory']/'C/repair.py').exists():
        body += '<p>' + link(f'{bundle}/C/repair.py', '单次修复策略（仅查看）') + ' · ' + link(f'{bundle}/C/repair_verification.json', '修复验证') + '</p>'
    for condition in VERSIONS:
        row = rows[condition]
        body += '<h2>' + condition + '：停止原因 / 诊断</h2><pre>' + escape(json.dumps({
            key: row.get(key) for key in ('stop_origin', 'stop_reason', 'abstention_reason',
                'initial_gate_reason', 'repair_gate_reason', 'diagnostics')}, ensure_ascii=False, indent=2)) + '</pre>'
    title = f'{task["model"]} / 第 {task["round"]} 轮 / {task["task_id"]} {task["task_name"]}'
    page(target/'summary.html', title, body)
    write_json(target/'summary.json', dict(task=task, conditions=summaries))
    playback_body = '<p>' + link('summary.html', '本实验 summary') + ' · ' + link('../../index.html', '本轮索引') + '</p>'
    playback_body += '<p>保存位姿的展示回放，不重跑策略、不重算物理与评分。无轨迹的条件明确显示初始场景。</p>'
    for condition, path, mode in playback_links:
        playback_body += f'<p><button data-src="{escape(path, quote=True)}">{condition}：{mode}</button> ' + link(path, '单独打开') + '</p>'
    playback_body += f'<iframe title="保存记录回放" src="{playback_links[0][1]}"></iframe>'
    playback_body += '<script>document.querySelectorAll("button[data-src]").forEach(b=>b.onclick=()=>{document.querySelector("iframe").src=b.dataset.src})</script>'
    page(target/'playback.html', title + ' · playback', playback_body)
    return f'tasks/{name}'


def index_page(path, title, tasks, prefix=''):
    body = ('<p>DeepSeek、Qwen 各 30 tasks × 3 轮；每个任务含 A/B/C。此目录仅整理开发试跑记录，目录名称不代表最终基准已冻结。</p>'
            '<p>A：原策略；B：验证后执行；C：初始拒绝后最多一次修复。表中状态为 task_success。</p>'
            '<p>summary 页面包含各项评分、验证与停止原因；playback 页面可切换 A/B/C。</p>'
            '<input id="search" placeholder="筛选模型、轮次、任务或失败" size="45">'
            '<table><thead><tr><th>模型</th><th>轮次</th><th>任务</th><th>A</th><th>B</th><th>C</th><th>查看</th></tr></thead><tbody>')
    for task in tasks:
        location = prefix + task['task_directory']
        body += ('<tr><td>' + task['model'] + '</td><td>' + str(task['round']) + '</td><td>'
                 + escape(task['task_id'] + ' ' + task['task_name']) + '</td>'
                 + ''.join('<td>' + verdict(task['success'][c]) + '</td>' for c in VERSIONS)
                 + '<td>' + link(location + '/summary.html', 'summary') + ' · '
                 + link(location + '/playback.html', 'playback') + '</td></tr>')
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
            index_page(folder/'index.html', f'{model} · 第 {number} 轮 · 30 tasks', round_tasks)
    for model in MODELS:
        index_page(ROOT/model/'index.html', f'{model} · 30 × 3',
            [dict(task, task_directory=task['task_directory'].removeprefix(model + '/')) for task in tasks if task['model'] == model])
    index_page(ROOT/'index.html', '最新三轮实验 · 180 tasks / 540 conditions', tasks)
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
    (ROOT/'README.md').write_text('''# 最新三轮实验整理

直接用浏览器打开 [index.html](index.html)，可筛选模型、轮次与任务，逐实验打开 summary 和 playback。

- [总体结果](OVERVIEW.md) · [逐条件 CSV](overview.csv) · [完整数据](overview.json)
- [DeepSeek：30 × 3](deepseek/index.html) · [Qwen：30 × 3](qwen/index.html)
- 每轮 `tasks/<任务>/summary.html` 为 A/B/C 对照；`playback.html` 可切换三个条件。
- 每条件 `v1|v2|v3/<任务>/summary.json` 与 `playback.html` 可直接查看；`paired/` 保留原始证据。
- 无执行轨迹的条件展示明确标注的初始场景；安全通过或验证接受不等于物理任务成功。
- [整理清单](collection_manifest.json) 记录原位置与文件哈希；`provenance/` 保留原汇总及原目录入口。原始目录完整保留。

此处是已有开发试跑的整理副本，不代表最终评估已冻结；没有新增模型调用或策略执行，原始评分保持不变。
AI 协助整理与生成回放，未推断成员归属或人工复核。`build_index.py` 可重新生成本目录索引。
''', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
