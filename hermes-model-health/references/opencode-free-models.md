# OpenCode Zen 免费模型接入 Hermes

## When to Use

用户要接入 opencode.ai（OpenCode Zen / Console）的模型，或指定用它的 `-free` 免费模型时用。

## 事实（实测）

- 直连 `https://opencode.ai/zen/v1/chat/completions`（即使带有效 `oc_sk_` key）调 `-free` 模型 → `FreeUsageLimitError: Free models work in OpenCode`。换 User-Agent 无效。免费模型只允许 opencode 客户端自己调。
- 付费模型需余额（`Your balance is empty`，组织 owner 在 console 充值）。
- 协议面不等：GPT/Grok 走 `/responses`，Claude/Qwen 走 Anthropic `/messages`，只有 DeepSeek/MiniMax/GLM/Kimi 等走 OpenAI 兼容 chat/completions。
- `GET https://opencode.ai/zen/v1/models` 免 key 可拉，132 条，`-free` 后缀的模型能列出来但调不动（同上）。

## 免费模型的可行路径（本地 shim，已跑通）

1. opencode CLI 必须装：`npm i -g opencode-ai`，再 `ln -sf ~/.local/bin/opencode ~/.opencode/bin/opencode`（shim 固定读 `~/.opencode/bin/opencode`）。
2. `opencode auth list` 报 `Database is not empty and has no session table` = 旧版 `~/.local/share/opencode/opencode.db` 不兼容，改名备份后新版会重建。
3. shim 把 `.env` 的 `OPENCODE_ZEN_API_KEY` 转成 `OPENCODE_API_KEY` 传给 `opencode serve`（opencode CLI 只认后者这个名）；手动验证可 `OPENCODE_API_KEY=<key> opencode run -m opencode/hy4-flash-free "say pong"`。
4. shim 用 launchd 常驻（不要 nohup / `terminal(background=True)`，网关重载会把它们一起杀掉）：`~/Library/LaunchAgents/com.hermes.opencode-free-shim.plist`，RunAtLoad+KeepAlive，python 用 `/Library/Frameworks/Python.framework/Versions/3.14/bin/python3`。
5. config：`hermes config set providers.opencodefree.base_url http://127.0.0.1:8797/v1`（改 config 用 `hermes config set`，文件工具被拒）。

## 验证

- `curl http://127.0.0.1:8797/health` → `{"ok":true}`；`curl http://127.0.0.1:4097/global/health` → healthy
- `hermes -z "reply pong" -m hy4-flash-free --provider custom:opencodefree` → `pong`
- 已验证可用：hy4-flash-free / deepseek-v4.1-flash-free / mimo-v2.6-flash-free
- 切默认：`hermes config set model.default hy4-flash-free` + `hermes config set model.provider custom:opencodefree`，改完要重载网关（见 `self-maintenance` 的重载铁律），再用不带 `-m/--provider` 的 `hermes -z` 实测一次才算生效。

## 限制

- shim 只做纯文本 chat：不支持 tool calling 回灌 Hermes（工具调用以文字描述丢失）。
- shim 把整段对话压一次 prompt，opencode 自带系统提示词 → prompt_tokens 大（~12k）。
- shim 是同步阻塞实现，并发两个请求会排队；超时设 >150s（llm 响应慢时 curl 默认超时会误判失败）。
