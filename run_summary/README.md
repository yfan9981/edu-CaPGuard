# 最新三轮实验整理

直接用浏览器打开 [index.html](index.html)，可筛选模型、轮次与任务，逐实验打开 summary 和 playback。

- [总体结果](OVERVIEW.md) · [逐条件 CSV](overview.csv) · [完整数据](overview.json)
- [DeepSeek：30 × 3](deepseek/index.html) · [Qwen：30 × 3](qwen/index.html)
- 每轮 `tasks/<任务>/summary.html` 为 A/B/C 对照；`playback.html` 可切换三个条件。
- 每条件 `v1|v2|v3/<任务>/summary.json` 与 `playback.html` 可直接查看；`paired/` 保留原始证据。
- 无执行轨迹的条件展示明确标注的初始场景；安全通过或验证接受不等于物理任务成功。
- [整理清单](collection_manifest.json) 记录原位置与文件哈希；`provenance/` 保留原汇总及原目录入口。原始目录完整保留。

此处是已有开发试跑的整理副本，不代表最终评估已冻结；没有新增模型调用或策略执行，原始评分保持不变。
AI 协助整理与生成回放，未推断成员归属或人工复核。`build_index.py` 可重新生成本目录索引。
