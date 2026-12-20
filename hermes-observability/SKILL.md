---
name: hermes-observability
description: "LLM可观测 SQLite traces token延迟错误率成本。Use when 分析token消耗调用延迟错误率"
triggers:
  - token/消耗/用量/token消耗/成本统计
  - LLM可观测性/observability/tracing
  - latency/延迟/响应时间
  - 跑任务慢/为什么慢/出结果慢/自检速度
  - 错误率/error rate
  - provider分布/model分布
  - cost/账单/估算费用
pitfalls:
  - 查询结果为空不代表写入失败——Gateway 重启后新代码才生效，且是异步写入；llm_traces.db 表在 0 行时延迟分析改读 agent.log
  - 延迟分析不要只看单一调用 latency：一个任务 = 每回合十几次调用 × 每次重发全部上下文，单次输入 token 中位数才是根因
  - ttfb 正常、总 latency 放大 5–10 倍（如首字 7s、总耗时 70s）= 流中途断连重试，不是模型/预填慢：改 prompt 没用，修复只能是重试，先看 `Stream drop`/`Broken pipe` 行
  - 命中 100% prompt cache 也不等于首字快（免费节点常 5–7s 队列）：缓存只省预填，不省排队；别用『缓存命中』当延迟解释
  - 直改 ~/.hermes/config.yaml 被守卫拒，性能旋钮一律用 hermes config set 写并 hermes config get 回读
  - DB文件存在但表为空是正常状态（Gateway 重启前旧代码未写入）
  - npm/全局 node 包安装反复超时（网络原因）—— OmniRoute 等 npm 包安装时遇到 180s 超时是常态，换镜像或预编译 binary 解决
  - npm 安装不完整（缺 node_modules）导致 omniroute 无法启动——症状是 `Error: Cannot find package 'commander'` 等 ESM import 错误，需重新完整安装
  - npm 安装可通过 `npm config set registry https://registry.npmmirror.com` 换国内镜像加速
---

# Hermes LLM 可观测性

## 核心文件

- **写入模块**：`~/.hermes/hermes-agent/agent/llm_trace.py`（threading fire-and-forget，不阻塞主循环）
- **查询脚本：无**——`llm_traces.db` 通常 0 行（2026-12-20 实测 0），脚本拿不到数据；查询走下方 sqlite3 数行数 + `agent.log` 一行命令，详细口径见 `references/latency-self-audit.md`
- **DB**：`~/.hermes/llm_traces.db`

## 数据库表结构

```sql
llm_traces (
  id, trace_id, span_id, parent_span_id,
  provider, model,
  prompt_tokens, completion_tokens, total_tokens,
  latency_ms, status, error, cost_usd,
  timestamp, duration_ms,
  cache_read_tokens, cache_write_tokens, reasoning_tokens
)
```

## 查询命令

```bash
# 先数行数：0 行就是“没数据”，不要假装有
sqlite3 ~/.hermes/llm_traces.db "SELECT COUNT(*) FROM llm_traces;"

# 0 行时用 agent.log 算（每行 API call #N 含 in=/out=/latency=/cache=）
python3 - <<'PY'
import re, statistics
lines = [l for l in open('/Users/aimac/.hermes/logs/agent.log', errors='ignore') if 'API call #' in l]
ins, lat = [], []
for l in lines:
    m = re.search(r'in=(\d+) out=(\d+) total=\d+ latency=([\d.]+)s', l)
    if m: ins.append(int(m.group(1))); lat.append(float(m.group(3)))
print('calls', len(ins), 'median in', statistics.median(ins), 'median latency', statistics.median(lat))
PY
```

## 延迟自查（「跑任务很久才出结果」）

**`llm_traces.db` 可能是空的（表在、0 行）**——不要据此说「没数据」。真实数据在 `~/.hermes/logs/agent.log`：每个 `API call #N` 行带 `in=/out=/latency=/cache=`，每个 `Turn timing:` 行带 `first_delta / prompt_build_ms`。

自查顺序：
1. 量基线：`in=` 的中位数、`>100k` 占比、延迟中位/p90。
2. 量回合：按 `conversation turn: session=` 分段数 `API call #N` 的次数（中位十几次 × 单次 10 万 token 就是几分钟的来源）。
3. 量固定基线：读 `~/.hermes/sessions/request_dump_*.json` 的 `request.body`（可能是字符串），拆 tools schema / system prompt 各段（`<available_skills>`、`MEMORY`、`USER PROFILE`）字符数。
4. 看压缩：`grep -i compress agent.log`，`threshold = 上下文窗口 × compression.threshold`；aux 摘要一次 24–33s 本身就是停顿。
5. 调旋钮（都用 `hermes config set`，直改文件被守卫拒）：`agent.disabled_toolsets: [kanban]`（~26k 字符 schema）、`compression.threshold 0.35`、`tools.tool_search.listing_max_tokens 2000`、`tool_output.max_bytes 20000`、`memory` 批量 `remove` 修剪 MEMORY.md。

完整脚本、验证代码、报告口径见 `references/latency-self-audit.md`。

**报告口径**：先给实测数字表（输入中位数/超 100k 占比/中位延迟/每回合调用次数/首字 p90），再给「改了什么 + 回读确认」，末尾一条下一步验证动作；不要先讲机制。

## 写入链路

`conversation_loop.py` 在以下位置调用 `llm_trace.write_trace()`：
- **成功路径**（line ~2135）：API call 完成后写入 status=success
- **错误路径**（line ~2977）：API 异常时写入 status=error

写入是 threading fire-and-forget，失败不阻断主循环。

## 定价表（USD per million tokens）

内置于 `llm_trace.py` 的 `_PRICING` 字典，覆盖：
`anthropic/*`, `openai/*`, `google/*`, `deepseek/*`, `zhipu/*`, `minimax/*`, `custom:zai`

未知模型使用默认费率 `(1.5 input, 7.0 output)`。

## 状态检查

```bash
sqlite3 ~/.hermes/llm_traces.db "SELECT COUNT(*) FROM llm_traces;"
```

## 使用方式
使用方式：
