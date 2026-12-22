---
name: agent-harness-evolution
description: agent harness 自演化：验证门 + 多版本回退。Use when 让 agent 改提示/技能/工具.
version: 1.0.0
author: Hermes
license: MIT
metadata:
  hermes:
    tags: [agent, harness, self-evolution, validation-gate, rollback]
    related_skills: [self-learning-methodology]
trigger_type: general
---

# Agent Harness 自演化：诊断—提议—验证—落地

Harness = 模型之外的运行时：context/state、agent control、action interfaces、verification/recovery。改 harness 通常比改提示更划算，但只有有验证门才能落地。无验证的自改会退化（prompt 膨胀、case 例外蔓延、在历史里删掉用户请求）。

## 一、四可编辑组件（按 ROI 从上到下）
1. **context/state**：历史压缩、截断、持久记忆、何时重建。
2. **agent control**：重试/循环拦截、停止条件、子 agent/并行、工具选择策略。
3. **action interfaces**：工具 schema、输出格式、artifact 处理（文件/网页/代码）。
4. **verification/recovery**：完成检查、独立复审、失败回退、预停止验证器（pre-stop verifier）。

先做 4 的验证/恢复，很多"模型能力不足"实际是没在完成前检查。

## When to Use
- 你要让 agent 改自己的提示/技能/工具/控制逻辑，或要判断一次 harness 编辑该不该保留。
- 场景：反复失败、成本过高、技能在新任务上失效、想做自演化但不确定验证够不够强。
- 不适合：只要改一句提示且能肉眼核对（直接改即可），或评估本身不可信。

## 二、四阶段循环
1. **Weakness mining**：只读执行轨迹，找失败模式。用配对回放（同一个执行状态、两种 harness 版本）而不是单次成功/失败。
2. **Proposal**：每个改动绑定一个失败机制，改动要小、可解释、可回滚。一次提 1–3 个改动，别整体重写。
3. **Validation**：held-out 任务 + 最近几批回归。接受条件=提升当前批且不劣化近期批；用新鲜独立验证数据，不用模型自评替代。
4. **Deploy + consolidate**：把分散修改合并成一个一致 artifact（同一组规则互相不矛盾），保留多个版本可回退。

## 三、验证门的硬规则
- **配对回放**：同状态、同输入、只换 harness 变量；记录 success/fail 及 token/工具调用/耗时。
- **等质量比成本**：省 token 必须在质量不降时成立；短回答不等于省钱（有时是没做完）。
- **无验证集的自改**：接受"能跑"=风险高。论文 2609.38372 明确指出这会让编辑方向靠模型自判。
- **防作弊**：prompt bloat（例外条款压制目标行为）、benchmark gaming（看过测试/泄漏）、evaluator tampering（改评分/绕过检查）。
- **侧效审计**：每个新编辑跑全量任务集，检查是否在其他任务上删除/覆盖了用户内容（如历史压缩删掉客户请求会让 τ²Bench 银行任务低于 seed）。

## 四、要不要做（决策）
- 适合：任务流长、失败可复现、能拿到 held-out、算力允许多轮。
- 不适合：小模型在易错环境（低阶模型提升有限甚至反退化）；需要人类信号（历史里没有的偏好/风险判断）；评估本身不可信。
- 有人类通道：把无法从历史推断的信号（容忍度、风险、格式偏好）显式传给 evolver，别让它靠猜。

## 五、参考基线（论文自报，未在本机复跑）
- Self-Harness（2606.09498）：9 模型×benchmark 组合全部提升，相对最高 +132%；弱模型/弱任务收益小。
- RHO（EMNLP 2026 findings，SWE-bench Pro 59%→78%，单轮、无外部评分）；Evo-Harness 在 TB2/SWE-bench/CL-Bench/τ²/WebArena-Infinity 五测在线学技能。
- HarnessCompass：GPT-5.4 SWE-bench 54%→66%（5 轮），可迁移到其他模型。
- Adaptive Auto-Harness：多发布系统在持续流上会回退到起点以下；决定排名的是 global-signal mining（读全历史）+ consolidation（合并编辑），不是 evolver 预算。

## 六、落地清单
1. 固定 seed harness + 3–5 个代表任务（含易错/长 horizon/隐状态）。
2. 每轮只提 1–3 改动，记录 diff 与理由。
3. 跑 held-out + 回归，输出表格（quality/cost/time/safety）。
4. 接受/拒绝理由写进 changelog；失败样本留作下轮 mining 数据。
5. 保留 N 个版本；任一回归立即回退。
6. 每周审计：prompt 长度、例外条款数、是否新增绕过检查的分支。

## 七、避坑
- 别只看 pass 率：长任务 rubric/partial 分数更能暴露"做了但没做对"（Odysseys 用 6.1 条 rubric/任务，最强仅 44.5% 全成功）。
- 别在单个 benchmark 上反复调：同分布过拟合一件事（输出截断/历史压缩往往只在特定分布有效）。
- 别把 self-modification 当自动无限循环：验证+回滚+权限（无人值守不得 merge/push 到 main）是同一套安全边界。
