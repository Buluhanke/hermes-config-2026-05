# 延迟自查（Hermes 跑任务慢）

## 数据源优先级

`~/.hermes/llm_traces.db` 可能 `COUNT(*)=0`（表在但没写入）——**不要据此下「没数据」的结论**。真实数据在 `~/.hermes/logs/agent.log`，每行都带 token 数、耗时、缓存命中。

## 1. 量基线（一次调用重发多少）

从 agent.log 抓所有 `API call #` 行的 `in=` / `latency=`：

```python
import re, statistics
lines = [l for l in open('/Users/aimac/.hermes/logs/agent.log', errors='ignore') if 'API call #' in l]
ins, lat = [], []
for l in lines:
    m = re.search(r'in=(\d+) out=(\d+) total=\d+ latency=([\d.]+)s', l)
    if m:
        ins.append(int(m.group(1))); lat.append(float(m.group(3)))
print('calls', len(ins), 'median in', statistics.median(ins), 'max', max(ins))
print('median latency', statistics.median(lat), 'p90', sorted(lat)[int(len(lat)*0.9)])
print('>100k:', sum(1 for i in ins if i > 100000), '>200k:', sum(1 for i in ins if i > 200000))
```

## 2. 量用户体感（一个回合多久出字）

抓 `Turn timing:` 行，`first_delta` = 用户等首字毫秒，`prompt_build_ms` = 每回合重建 prompt 耗时。

再抓「每回合调用几次 API」：按 `conversation turn: session=` 分段数 `API call #N`。中位 14 次、最大 50 次是常见的「一个任务几分钟」来源：**单次 10 万 token × 14 轮**。

## 3. 量固定基线构成（request dump）

`~/.hermes/sessions/request_dump_<session>_<ts>.json` 里 `request.body` 是真实 payload（可能是 JSON 字符串，需 `json.loads`）：

```python
import json
b = json.load(open(p))['request']['body']
if isinstance(b, str): b = json.loads(b)
for t in b['tools']:
    n = t.get('function', {}).get('name') or t.get('name')
    print(len(json.dumps(t, ensure_ascii=False)), n)
print('sys prompt chars', len(b['messages'][0]['content']))
```

system prompt 里用固定标记定位分段：`<available_skills>`、`MEMORY`、`USER PROFILE`、`Holographic Memory`、`# Hermes runtime environment`。

典型基线（每次调用都重发）：core 工具 schema ~90k 字符、skills 索引 ~26k（376 技能）、MEMORY.md 22k、USER.md 5.6k —— 合计 ~40k tokens，与 agent.log 的 `in=` 最小值对得上。

实测一次构成（~51k token）：system 78.5k 字符、工具 92k 字符（38 个，tool_search 16.7k、fact_store 8.6k 两项就占 25k）、对话历史 41k 字符。工具 schema 是最大可控块，禁用用不上的整组工具集最便宜；算收益时用 dump 里「工具名 → 字符数」求和，不要拿 26k 当常数（按实际启用工具变）。

## 4. 压缩是否在干活

`grep -i compress agent.log`：看 `context compression started: ... tokens=~N` 与 `done: messages=A->B`，以及 `Compression budget rearmed after provider-confirmed recovery: prompt=N < threshold=M`（M = 上下文窗口 × `compression.threshold`）。

aux 摘要模型一次 24–33s（`aux_call_duration_ms`），压缩本身就是可见停顿。阈值越高、压缩越晚、单次调用越贵。

## 5. 可调旋钮（按收益排序）

| 旋钮 | 写法 | 效果 |
|---|---|---|
| 禁掉整组用不上的工具 | `hermes config set agent.disabled_toolsets '["kanban"]'` | 14 个 kanban 工具 = ~26k 字符 schema 消失 |
| 压缩阈值 | `hermes config set compression.threshold 0.35` | 256k 窗口下封顶 131k → 92k |
| deferred 工具清单预算 | `hermes config set tools.tool_search.listing_max_tokens 2000` | 清单 4000t → 2000t |
| 终端输出上限 | `hermes config set tool_output.max_bytes 20000` | 单次终端输出 12-15k tokens → 5k |
| MEMORY.md | `memory` 工具批量 `remove`（一次 30+ op） | 22k → 9k 字符；重复日报/日更状态卡优先删 |
| 技能数量 | 删/归档不用技能 | 376 技能 = ~26k 字符索引，只能删才能降 |

**验证禁用是否生效**（不重启也能查）：

```python
import sys, yaml; sys.path.insert(0, '/Users/aimac/.hermes/hermes-agent')
from tools import toolsets as T
cfg = yaml.safe_load(open('/Users/aimac/.hermes/config.yaml'))
n = T._select_tool_names(sorted(T._get_platform_tools(cfg, 'desktop')), (cfg['agent'] or {}).get('disabled_toolsets'), False)
print('kanban left:', [x for x in n if 'kanban' in x])
```

`_select_tool_names(ets, disabled, quiet_mode)` 第三个参数是必填位置参数，少了会 `TypeError`。`_get_platform_tools` 里出现 `Unknown toolset: <mcp名>` 是正常的（MCP/插件工具要运行时注册）。

## 6. 慢是预填/队列，还是流中断重试？

先比同一行首字与总耗时，不要只看 latency：

```
API call #3: in=51347 ... latency=70.4s cache=51200/51347 (100%)
```

- `ttfb ≈ latency`（如 7.2s/7.2s）→ 排队/预填慢，减 prompt 或等节点；
- `ttfb 远小于 latency`（7.2s 首字、70s 总耗时，且 bytes 只有 2KB、chunks 几十）→ 流中途断连后整段重试，原因在 `agent.stream_diag: Stream drop ... Broken pipe` / `Streaming failed before delivery`。此时 70s 全部是浪费，重试是唯一手段；若频发，降低单次输出长度或等上游稳定，改 prompt 无效。
- 判因后才动旋钮：排队型才值得削输入 token，断流型不要。

## 7. 报告口径

先给「实测数字表」（单次输入中位数 / 超 100k 占比 / 中位延迟 / 每回合调用次数 / 首字 p90），再给「已改了什么 + 回读确认」，最后给一条下一步验证动作。不要先讲机制。
