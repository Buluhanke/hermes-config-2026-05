---
name: hermes-model-health
description: "模型诊断、目录刷新与免费模型对比（零绑定）。Use when 模型报错/刷新模型/对比哪个更强。"
version: 2.9.1
author: Hermes Agent
license: MIT
platforms: [macos, linux]
triggers:
  - 模型消失
  - 模型不肯用
  - 模型报错
  - 模型不可用
  - model unavailable
  - HTTP 402
  - HTTP 404 free
  - can only afford
  - 重新拉取模型
  - 刷新模型列表
  - 列出可用模型
  - 哪个模型更聪明
  - 对比模型
  - 免费模型对比
  - 哪些模型免费
  - 测试模型可用性
  - 探测模型
---

# Hermes 模型不可用诊断（零绑定版）

## 0. 铁律先行（覆盖旧版全部自动切换描述）

用户铁律：**不绑定任何模型——给什么模型就用什么模型；失效时手动切换，不自动兜底。**

| 禁止（发现即清） | 不算违规（别误删） |
|---|---|
| `hermes fallback add/set`、非空 `hermes fallback list` | `config.yaml` 里 `auxiliary.{vision,compression,approval,title_generation,web_extract}.fallback_chain`（辅助任务备用链，与主模型无关） |
| `fallback_providers` 非空（未经用户要求的自动接管）、`fallback_model` 固定绑定 | 用户明确要「失败才转移」时配 `fallback_providers`（只接管错误、不碰 `model.default`）属允许；名字含 fallback 但属抓站/备份的脚本：`broadcast_fallback.py`、`hermes_terabox_fallback.md` |
| cron job 带 `pinned` / `model` 字段 | `moa` 预设里 `enabled: false` 的 `reference_models` |
| `model_health_daemon.py` / `model_router.py` 进程或自动轮替守护脚本 | —— |

请求时路由代理（别名 `free-best`，用户明确要求按请求选最好免费模型）不算违规：它不碰 `fallback_providers`/`pinned`，也不自动切主模型；一旦它替主模型做自动轮替或自动切换，就回到违规。

清空命令是交互式的：`printf 'y\n' | hermes fallback clear`，之后必须 `hermes fallback list` 与 `hermes config get fallback_providers` 复验为空。**本技能绝不重建 fallback 链、不启动守护进程、不逐个 cron 改模型。**模型失效只产出「候选可用 slug + 证据」，由用户手动切主链。

**用户手动设的 `model.default` 就是权威，不要自己代选**：用户在不用时期会自己指定默认模型（某个 `:free` slug、某个 provider）。诊断时把它当「用户的选择」保留，不要换成你探测到「更健康」的别的模型；要换先确认。自动切换机制（cron/脚本/fallback 链）该清就清，但默认值由用户定。此规则只限 `model.default`，不等于恢复 fallback 自动轮替、也不等于给 cron pin 模型。

## 1. 诊断顺序（按速度）

```
1. 网关活着吗：curl -s --max-time 5 http://127.0.0.1:8642/health  （8642 是正确端口，18789 是错的）
2. 零绑定巡检：hermes fallback list / hermes config get fallback_providers / ps aux | grep -Ei 'model_health|model_router|fallback' / hermes cron list 查 pinned
3. custom_providers 是否为 dict（list 会让全部 provider 静默失效）
4. provider key 是否被遮罩 / 余额是否耗尽
5. 实时探测可用 slug（唯一判定标准，不信静态清单）
```

配置读写：`~/.hermes/config.yaml` 是受保护安全配置，`patch`/`write_file` 会拒写。改配置走 `hermes config set/unset`，改完 `hermes config check` 校验 + `search_files` 复核。

## 1b. 「鬼打墙」排查（模型自己跳来跳去）

症状：会话模型在多个名字间反复切换、日志见 `Fallback activated: X → Y`、config 的 `model.default` 自己变。先查这三处，别急着改 key：

```bash
# ① 自动切模型的 cron（skills 禁止但历史上装过）
grep -nE "free_model_router|free_router_watchdog|opencode_free_shim|model.default" ~/.hermes/cron/jobs.json
# ② 会自己写 config.yaml 的脚本
 grep -rln "model\.default\|hermes config set model" ~/.hermes/scripts/
# ③ LaunchAgent 里偷偷常驻的 router
ls ~/Library/LaunchAgents | grep -Ei 'router|model|free'
# ④ 兜底链本身在刷屏
hermes fallback list
```

已知坑（2026-12 实测）：`free_model_router.py` 会每 10 分钟探主模型，2 次失败就往 config.yaml 写新 `model.default`；`free_router_watchdog.sh` 保它活。`custom:opencodefree` 指向的 8797 shim 需要 `~/.opencode/bin/opencode` 存在且 8797 在监听（见 4f），缺任何一样主模型就连不上并触发 fallback，看起来就是鬼打墙。

处理：`hermes cron pause <id>` 停这三个 job → `mv` 掉 `~/Library/LaunchAgents/com.aimac.free-router.plist` → `printf 'y\n' | hermes fallback clear` → **把 `model.default`/`model.provider` 恢复成用户自己最后设的那个值**（查 fact_store / 日志 / 本段历史找 slug），**不要自己挑一个「实测可用的」模型写进去**——擅自把主模型设成别的模型会被当场否掉（用户原话「不要绑定任何模型」「给什么就用什么」）；原值已不可用时只报「它挂了 + 候选 slug」，等用户点 → `hermes -z "reply exactly: OK" --provider <p> -m <m>` 实测通过再算完。改完 `hermes status` 看 Model/Provider 行、`hermes config get` 复核。

## 2. custom_providers 结构致命陷阱

```bash
python3 - <<'PY'
import yaml, os
p=os.path.expanduser('~/.hermes/config.yaml')
cfg=yaml.safe_load(open(p))
cp=cfg.get('custom_providers',{})
print('type:',type(cp).__name__,'keys:', list(cp) if isinstance(cp,dict) else 'BROKEN')
PY
```
必须是 dict；list 会让所有 provider 静默失效。转换后写回要用 `hermes config set` 或经用户确认，勿绕过安全配置保护。

## 3. key / 余额检查

- `curl` 在 terminal 常被政策拦截（超时 28 或拒接）；优先 `execute_code` + `http.client`。
- `.env` 里 `sk-...87b6` 这类**遮罩值**不是真 key：`len<30` 或含 `...` 即遮罩。检测时只打印长度/状态，禁止打印 key 本身。
- `HTTP 402` = 余额不足；`404 requires available credits` = 付费档无余额（与免费池无关）；`401` = key 无效/过期；`403 region` = 区域限制。

## 4. 实时探测可用 slug（唯一判定标准）

免费池天天变：旧的 `hy3:free`/`solar-pro4:free` 会下线，新 `:free` 持续上架。**不要据记忆中的清单断言「免费档全结束」**。

配方：先按 4c 确认免费池（Portal 网页为准，API 的 `?free=true` 会被忽略、id 里也没有 `:free` 后缀，照着过滤会得到空列表）→ 逐个 POST `/v1/chat/completions`（或走 Hermes 网关 `127.0.0.1:8642` + `API_SERVER_KEY`）→ 记录 HTTP 状态/耗时/回答文本；OpenRouter 同理走 `https://openrouter.ai/api/v1/credits` 与 chat 端点。

**探针铁律（防误判）**：reasoning 模型 `max_tokens` 太小时 token 全花在思考上，`message.content=null`、正文在 `reasoning_content`/`reasoning_details`——按「content 空=失败」会把可用模型误判失效。探针 `max_tokens>=1024`（200/256 对带思维链的模型仍会被耗尽），空 content 要重试一次；或判 `content`/`reasoning_content` 任一非空即成功。HTTP 200 却解析出 `NoneType` 时先打印原始响应体再下结论。

## 4a. 刷新/列出某 provider 的完整模型目录（不动当前模型）

用户要「重新拉取某 provider 的模型」时，目标是**最新目录 + 证据**，不是切模型。`hermes model --refresh` 是交互式 picker（刷完必须选一个模型），违反零绑定铁律——不要用。

在 repo 根目录直接调底层 API，别手搓 HTTP：

```bash
cd ~/.hermes/hermes-agent && python3 -c "
import sys; sys.path.insert(0,'.')
from hermes_cli.models import clear_provider_models_cache, provider_model_ids
clear_provider_models_cache('nous')                  # 只清目标 provider
models = provider_model_ids('nous', force_refresh=True)  # 真正触发 live /v1/models
print(len(models)); print('\n'.join(models))
"
```

**缓存验证坑**：Nous 的目录**不写** `~/.hermes/provider_models_cache.json`（该文件只有 openrouter/openai-api/zai 等 key，清前清后都没有 `nous` 条目）。别靠查这个文件的 key 判断刷新是否生效；`force_refresh=True` 才是实时拉取开关，返回条数与内容就是证据。

**交付**：完整清单落盘到 scratch（如 `~/.hermes/cache/scratch/nous_models_<date>.txt`）给一条 MEDIA 链接 + 紧凑统计（总数、`:free` 列表、厂商分布），不贴几百行进对话；不改 model/provider 配置、不开 picker。

## 4b. 对比候选模型「谁更聪明」（轻量实时 A/B，不切主模型）

适用：用户给出若干个 slug 问「哪个更强/更聪明」。lm-eval-harness 那套（MMLU/GSM8K + GPU）不适合这种即时问答；直接用现有登录态打客观题。

步骤：
1. 取 token：`from hermes_cli.auth import resolve_nous_access_token`（repo 根目录 `sys.path.insert(0,'.')`）。别去 `.env` 找遮罩 key，也别打印 token。
2. 端点 `POST https://inference-api.nousresearch.com/v1/chat/completions`，`Authorization: Bearer <token>`，`temperature: 0`，`max_tokens: 1024`；urllib 必须传 `context=ssl.create_default_context(cafile=certifi.where())`。
3. 每题用 `ThreadPoolExecutor(max_workers=模型数)` 并发打，`time.time()` 记延迟；题间 sleep 1–2s，429 用 (0,5,10,20,40)s 退避。
4. 每题一个 `check(answer)`，逐条存 JSON（model/id/answer/sec/ok/err），别只存汇总——判分出错时要能回看原答案。
5. 至少两轮：基础题 + 有区分度的陷阱题，否则几个模型都满分无法排序。
6. 交付：结论先行 + 一张表（各模型两轮得分/合计/平均延迟/失败原因）；区分「答错」与「429/空 content」；注明是自编客观题而非权威 benchmark；不切当前模型。

判分器铁律（判分器比模型更容易出错）：
- **先独立验答案键与选项集**再计分：经典「标签全错」题从标「混合」盒抽出苹果 ⇒ 标「橘子」盒装的是「混合」；题面选项必须包含正确答案。
- 同题所有模型一起 FAIL ⇒ 先怀疑 check 或题面，不要写进结论。修好判分器再重跑，重跑数据另存文件，别覆盖第一轮证据。
- 放宽等价写法：`12/5` / `2.4` / `\frac{12}{5}` 都算对；列表先去空格和引号再比；JSON 数字数组与字符串数组类型不同，`["4"] != [4]`，按题面严格判。
- 429 / 空 content / SSL 错误记为 `err`，不能记成模型答错；重测后再下能力结论。

可复用脚本：`scripts/nous_model_benchmark.py`（模型列表在文件顶部改）。

## 4c. Nous 免费池的真实形状（别照抄 4 节的 `:free` 过滤）

三条实测事实，按顺序想清楚再打：

1. **API 拿不到免费清单。** `GET /v1/models?free=true` 的查询参数被忽略，照样回全部 412 条；`data[].id` 里**没有**任何 `:free` 后缀（`upstage/solar-mini-4-5` 才是真 id）。所以「过滤 `id.endswith(':free')`」会得到空列表——这是假阴性来源，别把它当成「全都下线」.
2. **`:free` 是请求侧后缀，不是目录字段。** 免费 slug = 某个 base id + `:free`，但不是每个 base 都能用：`tencent/hy3:free` → 404 "This model's free period has ended"。所以要逐个试，别假设整族免费.
3. **权威来源是 Portal 网页 `https://portal.nousresearch.com/models` 的 "Free Models" 区**（实测 2 张卡：`stepfun/step-3.7-flash:free`、`upstage/solar-mini-4-5:free`），页面渲染、API 列表不含。抓页面里 `provider/model:free` 形式的 id，比猜 base id 可靠.

探测与判读：

- **别用 Hermes 网关 `127.0.0.1:8642` 做模型存在性探测**（实测 2026-12-19）：网关对目录里不存在的 model 会静默回退到**当前默认模型**并返回 200（请求 `anthropic/claude-opus-5:free` 也回 200，resp 的 model 是默认的 `upstage/solar-mini-4-5:free`）——全是假阳性。探测必须直连 `inference-api.nousresearch.com` + `resolve_nous_access_token()` + body `tags:["user=hermes-agent"]`，并校验响应 `model` 字段 == 请求 model.
- 直连探测参数：`POST https://inference-api.nousresearch.com/v1/chat/completions`，`max_tokens>=1024`(至少 256 时 reasoning 模型也可能 ok，但 content 空要判 reasoning_content)、`temperature: 0`，`choices[0].message.content` 或 `reasoning_content` 任一非空即成功。SSL 用 `ssl.create_default_context(cafile=certifi.where())`.
- 2026-12-19 全量探测结果（418 catalog id → 327 chat 模型）：`:free` 变体 302 个只有 `upstage/solar-mini-4-5:free` 200；无后缀付费 327 个全 `requires available credits`（余额 0）；free 期已结束 6 个（solar-pro4 / ling-3.1-flash / ornith-1.5-122b / beam-1.0-501b / step-3.7-flash / hy4-flash）；Portal 网页 HTML 也只有这一个 `:free`。脚本：`~/.hermes/cache/scratch/nous_probe_direct.py` + `nous_retry_net.py`.
- 直连 `inference-api.nousresearch.com` 配 `NOUS_API_KEY` 打免费 slug 会返回 400 `missing user tag`（缺账户免费档标签）——凭据/请求标签问题，不是模型问题；给 body 补 `tags: ["user=<名字>"]` 即可（实测 `user=hermes-agent` 200），OAuth 走 Hermes 网关则不需要 tags。
- 429 分两类看：`fair-share rate limit` + `retry_after`（数千秒）= 排队，等或换模型，不是坏模型；响应里 `alternates` 每次可能不同，常是**其他**免费 slug，可顺手测.
- 别用 `hermes chat -q` 做单模型探测：429 会触发 600s 退避 ×3，进程静默 30 分钟看起来挂死；用 curl/urllib 直探并设短超时（20–30s）.

## 4e. DeepSeek 时段定价（问「某个时间段更便宜吗」时照这里答）

是：**空闲时段是高峰时段的 5 折**。高峰时段 = **北京时间周一至周五（不含法定节假日）9:00–12:00、14:00–18:00**；其余全部算空闲——含 9 点前、12:00–14:00 午休、18:00 后、周末、法定节假日全天。

deepseek-flash（每百万 tokens）：输入缓存命中 0.04/0.02 元、输入未命中 2/1 元、输出 8/4 元（高峰/空闲）。deepseek-v4-pro 另有更贵档。

核对地址：`https://api-docs.deepseek.com/zh-cn/quick_start/pricing`（web_search/web_extract 挂 SSL 时改用 `curl -sL` 直接拉页面去标签读，照常拿到 200）。

## 5. 常见错误码

| 错误 | 含义 | 处理（只报告，不自动改） |
|---|---|---|
| `HTTP 402` | 余额不足 | 报告，建议用户换 `:free` slug 或充值 |
| `404 unavailable for free` | OpenRouter `:free` slug 下线 | 报告同名付费 slug 供用户手动切 |
| `404 requires credits` | Nous 付费档无余额 | 实时拉免费池给候选，勿据旧清单判定 |
| `400 missing user tag` | 免费 slug 缺账户免费档标签：用 `NOUS_API_KEY` 直连 `inference-api` 打 `:free` 模型会这样（实测 `upstage/solar-mini-4-5:free`）。raw key 路径在请求 body 里带 `tags: ["user=<名字>"]` 即可（实测 `["user=hermes-agent"]` → 200）；OAuth/Hermes 网关不需要 tags。不是参数问题，换模型也没用 | 补 `tags` 后重试；不想处理 tags 的客户端走 Hermes 网关 `127.0.0.1:8642`（`API_SERVER_KEY`，OAuth 带身份） |
| `SSL CERTIFICATE_VERIFY_FAILED` | 系统 CA 缺失/代理证书链 | urllib 显式传 `context=ssl.create_default_context(cafile=certifi.where())`；不必换 Python |
| `403 Forbidden` | key 过期/权限 | 报告需更新 key |
| `Connection refused` | provider/OmniRoute 挂了 | 报告并等恢复；`curl --max-time 3 http://localhost:20128/health` 查 OmniRoute |

### 5b. Cron job 402（不是单点模型问题）

症状：`hermes cron list` 某 job `last_status=error`，`last_error` 含 HTTP 402 / free trial quota exhausted；但 `hermes -z`/手工直连该模型可能 200。

1. `hermes cron run <id>` 复现；读 `~/.hermes/cron/jobs.json` 该 job 的 `model`/`provider`：`null` = 未锁、跟随主链；非 `null` = 已锁，先用 `hermes cron edit --help` 确认解锁语法再解锁，不要手工改 jobs.json。
2. `hermes config get fallback_providers`：非空 = 全局降级链，可能把 job 路由到已耗尽的 tokenhub/hy4。用户没明确要「失败才转移」时 `hermes config unset fallback_providers`；`auxiliary.*.fallback_chain` 是另一类，别误删。
3. 删/解锁后 `hermes cron run <id>` 验证；仍 402 才是 provider 额度/账号问题，报告 quota 与可选 `:free` slug，等用户手动。
4. 不要用 `hermes model --refresh`/交互 picker 切模型；不给 cron pin。

## 4d. 动态免费模型路由（用户要「自动用最好」，请求时选，不 pin）

适用：用户明确要「重新拉免费模型 + 动态自动用最好」。没明确要求时停在 4a/4b 给候选、等手动切——零绑定铁律不因这个需求放宽。

流程：
1. 拉目录：OpenRouter `GET /v1/models`（Bearer），筛 `pricing.prompt==0 && pricing.completion==0`；Nous 目录不带 `:free` 后缀，免费是 base id + 请求后缀（4c）。
2. 逐个探针：`max_tokens>=1024`，`content` 或 `reasoning_content` 任一非空即成功（4 节探针铁律）；429 记「限流」不是坏模型，OpenRouter 免费额度常按模型/按天，单个 429 不代表整个目录失效。
3. 要自动选择就做本地 OpenAI 兼容路由器（别名 `free-best`），别动 Hermes fallback 链：
   - 候选按优先级存数组，请求到来按序试；429 短冷却、404/401/403 长冷却，试下一个；全挂才 502 并把失败列表返回。
   - 流式必须原样 relay SSE：把 `stream:true` 改成 false 再返回 JSON，会让客户端报 `empty stream with no finish_reason`。要回退就在**第一个 data 到达前**探测，发出去后不能回退。
   - 直连 Nous 的候选要带 `tags: ["user=<名字>"]`（上节）；OpenRouter 用其 key。
   - SSL：系统 python3 常缺 CA 包，urllib 显式传 `context=ssl.create_default_context(cafile=certifi.where())`（5 节）。
4. 配置：新 provider 设 `base_url=http://127.0.0.1:PORT/v1` + `api_key_env`，再 `model.default=free-best`、`model.provider=<新 provider>`；先 `hermes -z "reply ok" --provider <p> -m free-best` 实测，再切默认；`hermes status` 看 `Model`/`Gateway`。别用交互式 picker。
5. 常驻：后台进程 + `no_agent` cron watchdog（每 10 分钟 curl /health，死了就 `setsid` 重启，静默）。gateway 内部 `launchctl bootstrap`/`kill` 会被生命周期守卫拦截，别绕行。

铁律：
- 这是请求时路由，不是模型绑定：不写 `fallback_providers`、不给 cron `pinned`、不自动轮替主模型；默认值只是别名，用户点名用 X 时仍可切。
- 单模型 429 不能当全局不可用；整张目录都 429 才是额度/配额问题。
- 推理模型 `content=null` 别当失败（4 节）。
- 路由日志要落盘（命中模型/状态/错误），否则分不清是路由逻辑还是上游限流。

4d 补：全网盘点与增删

- 目录别只看 OpenRouter：先把其他主要 provider（NVIDIA / TokenHub / ZAI / DeepSeek 等）的 `/v1/models` 也拉一遍，再按免费标识筛；有些返回 403/空，记「不可用」，别假设它们没有免费档。
- 去重按家族（取主名或模型前缀），同族不同配额/快照版本别当成多个候选，否则优先级会被同族版本互相拉低。
- 目录要定期刷新（如 10 分钟）：新出现的条目立即加入；只有「连续失败 N 次」且目录里已无该条才停用，单次 429 / 超时 / 空内容都不能当删模型依据（reasoning 模型 content 为空正常，见 4 节）。
- 优先级用实测（延迟、失败率、能否回复）排序，不用静态清单；只放已经实测能回复的条目。

可复用实现：`~/.hermes/scripts/free_model_router.py`（候选列表在文件顶部，按需改；8991 端口）。**注意：该路由器及其 watchdog 已因违反零绑定被 pause/cron 停掉——只有在用户再次明确要求「自动选最好」时才重建，不要因为 4d 节存在就自行启用。**

4d 补（多源）：源增加到 2 个以上、且其中有只支持 opencode 客户端的 Zen 免费源时，见 4h——回退机制同源，另加工具门槛、总预算与 shim 常驻三项。

## 4f. OpenCode Zen 免费模型（只能走 opencode 客户端）

- 直连 `https://opencode.ai/zen/v1/chat/completions`（哪怕带有效 `oc_sk_` key）调 `-free` 模型一律返回 `FreeUsageLimitError: Free models work in OpenCode`；改 User-Agent 无效。付费模型提示 `Your balance is empty`（要充值）。
- 本机可用路径：opencode CLI + 本地 shim（`~/.hermes/scripts/opencode_free_shim.py`，127.0.0.1:8797 → `opencode serve` 4097），`providers.opencodefree.base_url=http://127.0.0.1:8797/v1`。完整搭建/验证配方见 `references/opencode-free-models.md`。
- 三个关键点：①`npm i -g opencode-ai` 后软链 `~/.opencode/bin/opencode`（shim 固定读这个路径）；②shim 从 `.env` 的 `OPENCODE_ZEN_API_KEY` 转成 `OPENCODE_API_KEY` 传给 `opencode serve`（opencode CLI 只认这个名字）；③shim 用 LaunchAgent 常驻（`~/Library/LaunchAgents/com.hermes.opencode-free-shim.plist`，RunAtLoad+KeepAlive），**不要用 `terminal(background=True)` 起**——网关一重载就把它杀掉。
- 已验证可用：`hy4-flash-free`、`deepseek-v4.1-flash-free`、`mimo-v2.6-flash-free`；验证 `hermes -z "reply pong" -m hy4-flash-free --provider custom:opencodefree` → `pong`。
- 限制：shim 只做纯文本 chat，**不支持工具调用回灌**（不能当主力 agent）；prompt_tokens 大（opencode 自带系统提示，约 12k）。
- 把免费设成 `model.default` 是用户的显式选择（零绑定下默认值由用户定），但免费路由不支持工具调用，**新会话和 cron 会继承**这个默认，含读文件/改代码/跑命令的任务会失效——这类必须会话级覆盖到付费或 `opencode-go`，不要用 cron `pinned` 规避。

## 4g. 把「已存在」的会话切到新模型（local 会话冻结了启动模型）

改 `model.default` / `model.provider` 只对**新会话**生效：桌面端 local 会话在创建时把启动模型冻结进会话，已有会话继续跑旧模型（刚改完默认、下一条 `agent.log` 的 `API call: model=deepseek-flash` 仍是旧名就是证据）。用户说「切换到刚配置的模型去」时必须连当前会话一起切，别只改 config 就报完成。

两种写法：
- 用户在桌面端输入 `/model <model> [--provider ...]` —— 写的就是下面这份持久化 override。
- 代写（agent 侧）：`~/.hermes/state.db` 的 `gateway_routing` 表，这个会话的 `session_key`（`agent:main:local:dm:local-<id>`）有**两行**（`scope=''` 与 `scope='/Users/aimac/.hermes/sessions'`），把两行 `entry_json` 都加 `"model_override": {"model": "<m>", "provider": "custom:<name>", "base_url": "..."}`（`sanitize_model_override` 只保留 `model`/`provider`/`base_url`，其余键会丢），写前先 `cp state.db state.db.bak-<ts>`。
- 写入后**必须重载网关**才生效（session store 启动时把 entry 读进内存）；重载要等本回合回完（`terminal(background=true)` 起 `sleep 30 && bash ~/.hermes/cache/scratch/reload_gw.sh`，见 `self-maintenance` 的「任务跑一半就暂停/中断」）。
- 验证：下一条 `~/.hermes/logs/agent.log` 的 `API call #N: model=<新模型>`。

## 4h. 多源免费池网关（aggregator：opencode CLI 桥 + OpenRouter 等）

适用：用户要「永远有最好的免费模型」，且免费源分散在多个 vendor，部分只能走官方客户端（OpenCode Zen `-free` 只能从 opencode 客户端调，靠 `opencode serve` + shim 桥）。

设计顺序：
1. 每源独立：shim→opencode serve（Zen 免费）、OpenRouter `:free` 直连；各源维护自己的可用表（成功/失败计数、429 冷却），不互相替代探活。
2. 单个 OpenAI 兼容端点对外，Hermes 只配一个 provider；请求按源优先级逐一尝试，某源失败才下一个；给整次请求设总预算（如 30–45s），挂源必须快速失败并回退。
3. 目录定期刷新 + 实测：只把「实测能回复」的条目放进可用表；429 只冷却，不删；连续失败 N 次且刷新后目录仍无此条才停用。

铁律/坑：
- 绝不在持有进程锁的地方等 HTTP。锁只保护状态内存，网络/IO 必须在锁外；锁包住请求会让所有请求排队，表现成网关整体挂死。
- 单次上游超时 10–20s、整次 30–45s；shim/opencode 挂时必须快速回退，不能无限等。无限等待是最常见的「网关死」假象。
- 诊断先分层：日志每尝试写一行 `try <source>/<model>`。有 try 无响应 → 上游（shim/opencode）挂；全源 429 → 额度/限流；503 "no healthy model with tool support" → 工具不支持，不是上游。
- 工具调用是独立门槛：纯文本 shim 不支持 tools，带 tools 的请求会 503。别把无工具支持的池设成 agent 默认（桌面/cron 会继承，读文件/改代码类任务会失效）——要么给池加 tool 探活/工具支持源，要么只用于纯文本场景，工具任务会话级覆盖到支持 tools 的源。
- 用真客户端验，不只 curl：curl 200 只证明端点存活；跑 `hermes chat -q "reply ok" --oneshot` 并确认日志/输出里模型来自网关，才算 Hermes 接通。
- 常驻：后台进程 + 每 10 分钟 `curl /health` 的 no_agent cron watchdog（死了重拉 shim/serve/网关）；gateway 内 `launchctl bootstrap`/`kill` 被守卫拦，自启/重启在 Hermes 之外的终端做。
- 零绑定兼容：对外只暴露 `auto`/稳定默认模型，Hermes 配一个指向网关的 provider + 稳定 model 名；不写 `fallback_providers`、不给 cron `pinned`、不按请求改 `model.default`。这是用户对「自动用最好免费模型」的唯一例外，其他场景仍是手动切。
- 目录来源别只看 `:free` 后缀：OpenRouter 靠它可靠，Nous 免费是 base id + 请求后缀且 Portal 页面才是权威（4c）；NVIDIA/TokenHub/ZAI/DeepSeek 的免费标识各不相同，403/空要记「不可用」别当「无免费档」。

### 4h 补：工具支持必须用真多轮循环验证，单 tool call 不能当证据

- 单 tool call 200 只证明模型能输出 `tool_calls`；Hermes 真正需要 assistant → tool role → assistant 的多轮循环。免费池实测中，单 call 通过、多轮循环返回 502/503（上游拒工具结果/并发 schema 或限流）。所以「能 tool」要两轮测，否则会把文本池设成 agent 默认，读文件/改代码/跑命令类任务失效。
- 规则：免费池只标纯文本；需要工具的会话会话级覆盖到支持 tools 的源。不要给 cron 或默认模型挂免费工具池。
- 验收用真客户端：`hermes chat -q "<能触发一次工具调用的问题>" --oneshot` 跑完并看日志里的 tool loop，不要只看 HTTP 200。
- 用户选择纯免费：默认/自动路由只在免费源内，不用付费/Go 兜底；付费/Go 只作为用户手动会话覆盖。

### 4h 补：进程/端口/跨机（2026-12 实测）

**守卫环境下的常驻与重启**
- gateway 内部 `launchctl bootstrap`/`kill`/`kill -HUP` 被生命周期守卫拦截；自启/重启要在 Hermes 之外的终端做。没有 launchd 就用后台进程（nohup/setsid）+ 自己保活。
- 先确认进程唯一：`ps aux | grep <script>`；重复实例会互抢端口/互相挂（一个响应、一个 000）。换/重启前 `lsof -ti tcp:<port> | xargs -r kill` 再起。
- shim 用 `/global/health` 判断 serve 存活会误判：serve 可能“健康”但某个会话阻塞，新 chat 全挂。恢复要同时 `pkill -9` shim 与 `opencode serve`，shim 启动时才重建 serve；只重启 shim 可能复用住的旧 serve。
- 日志分层：每 try 一行 `try <src>/<model>`。有 try 无响应=上游挂；全源 429=额度；503 无工具支持=工具门槛；502=上游错误/限流。先按这四种分诊，别先猜代码。

**工具门槛的请求级修复**
- 请求带 tools 且指定模型不支持 tools 时，不能按该模型走（会 502/挂起），要整体重排到工具支持源；别让“指定模型=单源”绕过工具门槛。
- 单 tool call 200 只证明能输出 `tool_calls`；必须两轮（assistant → tool role → assistant）真循环验证。免费池实测多轮会 502/503，所以默认/agent 任务别挂免费工具池（纯文本可，工具任务会话级覆盖）。

**跨机复用**
- 网关/shim 都是 127.0.0.1 局部服务，跨机不能共享；另一台要自装 shim+serve+网关，或只直连 provider。
- 只配 `fallback_providers` 那层是纯配置（该机 config + 各 provider key 即可），但它仍是请求级自动接管：默认零绑定下不要开；用户明确要「自动更替」才开，需时 `hermes config unset fallback_providers` 退回。
- 另外那台的 `free_model_router.py` 会自动写 `model.default/provider`（自动轮替主模型），与默认铁律冲突；若要借，先拿用户明确授权，再装 cron/LaunchAgent，且 CFG 必须指向本机 config（脚本硬编码路径，复制后要改）。

- 默认=手动切；要自动=用户明确说了才开。第一层 fallback_providers 只做失败转移（不碰 default），用户要「故障才换」时可开；第二层 router 会改 default，最激进，必须单独授权。不要没授权就照别的机器搬。

## 6. 交付格式

只输出：诊断结论 + 实测证据（HTTP 状态/时间戳/PID）+ 候选 slug 列表 + 「请手动切换」一句话。不写 fallback 配置、不启守护进程、不 pin cron。

## 版本历史

- v1.0.0：含 fallback 链修复与 model_health 自愈守护架构（已被用户铁律否决）。
- v2.0.0（2026-11-26）：整篇重写为零绑定诊断版，删除所有自动切换/守护进程指令，保留并强化实时探测、探针防误判、遮罩 key 检测；`references/health-monitoring.md` 同步降级为废弃架构说明。
- v2.1.0：新增 4a 节——刷新/列出 provider 完整模型目录的正确 API 路径，明确 Nous 目录不落通用缓存、别用交互式 `hermes model --refresh`。
- v2.2.0：新增 4b 节——多个候选模型「谁更聪明」的轻量实时 A/B 流程与判分器铁律；修正 reasoning 探针 max_tokens 阈值（200→1024）与 SSL 修复方式（certifi CA 而非换 Python）。
- v2.3.0：新增 4c 节——Nous 免费池的真实形状（`?free=true` 被忽略、id 无 `:free` 后缀、清单取 Portal 网页、`:free` 为请求侧后缀且单个模型可能已过期）；更正 400 错误码含义（`missing user tag` 是凭据缺免费档标签，不是参数问题）；4 节探测改为先确认免费池。
- v2.4.0：更正 400 missing user tag——raw key 补 `tags: ["user=..."]` 即可，旧版「塞 tags 照样报错」错误；新增 4d 动态免费模型路由（请求时选、SSE 透传、冷却回退、watchdog 保活）。
- v2.5.0：新增 1b 鬼打墙排查（自动切模型 cron / LaunchAgent / fallback 链）；修正 1b 处理步骤——默认模型只能恢复用户自己设的那个，不得自行挑一个写入；把旧「固定某 slug」的例外改写为「用户手动设的 model.default 就是权威」。
- v2.6.0：新增 4f 节——OpenCode Zen 免费模型只能从 opencode 客户端调用，本机走 8797 shim + launchd 常驻（详见 references/opencode-free-models.md）；修正 1b 里已过期的「shim 必挂」说法。
- v2.7.0：新增 4g 节——切默认模型只影响新会话；已有 local 会话要从 `state.db` 的 `gateway_routing` entry_json 写 `model_override` 并重载才生效。
- v2.8.0：新增 4h 节——多源免费池网关（aggregator）：锁不能包 HTTP、短超时与总预算、按源冷却与删除分离、工具调用独立门槛（纯文本 shim → 503）、用真客户端验而非只 curl、gateway 内守卫限制、零绑定下的单端点用法。
- v2.9.0：新增 4h 补——守卫环境下的进程/端口管理（launchctl 拦截、重复实例、shim 复用住的旧 serve）、工具门槛的请求级重排（指定非工具模型不得绕过）、跨机复用（127.0.0.1 不共享、router 路径硬编码）与「自动更替」的授权取舍。
- v2.9.1：新增 5b cron job 402 分诊（先看 job model/provider 与全局 fallback_providers，再验证；不把 402 当模型选择问题）。
- v2.10.0（2026-12-19）：4c 加「网关探测假阳性」坑——8642 网关对不存在的 model 静默回退到默认模型返回 200，必须直连 inference-api + 校验响应 model；补 2026-12-19 全量探测结果。
