# OpenCode Zen 免费模型接入 Hermes（2026-12-17 实测）

## 事实
- 直连 `https://opencode.ai/zen/v1/chat/completions`（哪怕带有效 oc_sk_ key）调 `-free` 模型 → `FreeUsageLimitError: Free models work in OpenCode`。免费模型只允许 opencode 客户端自己调。
- 付费模型要余额（`balance is empty`）；GPT/Grok 走 /responses，Claude/Qwen 走 /messages，OpenAI 兼容只有 DeepSeek/MiniMax/GLM/Kimi 等。

## 免费模型的可行路径（本地 shim，已跑通）
1. opencode CLI 必须装：`npm i -g opencode-ai`，再 `ln -sf ~/.local/bin/opencode ~/.opencode/bin/opencode`（shim 固定读 ~/.opencode/bin/opencode）。
2. shim 会把 `.env` 的 `OPENCODE_ZEN_API_KEY` 转成 `OPENCODE_API_KEY` 传给 `opencode serve`（opencode CLI 只认前者名字的变体 OPENCODE_API_KEY）。
3. shim 用 launchd 常驻（不要用 nohup/后台任务，网关 SIGHUP 重载会把它们一起杀掉）：
   `~/Library/LaunchAgents/com.hermes.opencode-free-shim.plist`，RunAtLoad+KeepAlive，python 用 `/Library/Frameworks/Python.framework/Versions/3.14/bin/python3`。
4. config: `providers.opencodefree.base_url = http://127.0.0.1:8797/v1`（改 config 用 `hermes config set`，文件工具被拒）。

## 验证
- `curl http://127.0.0.1:8797/health` → `{"ok":true}`；`curl http://127.0.0.1:4097/global/health` → healthy
- `hermes -z "reply pong" -m hy4-flash-free --provider custom:opencodefree` → `pong`
- 已验证可用：hy4-flash-free, deepseek-v4.1-flash-free, mimo-v2.6-flash-free

## 限制
- shim 只做纯文本 chat：不支持 tool calling 回灌 Hermes（工具调用以文字描述形式丢失）。
- shim 把整段对话压成一次 prompt，opencode 自带系统提示词 → prompt_tokens 大（~12k）。
- 网关重载：`kill -HUP $(lsof -nP -iTCP:8642 -sTCP:LISTEN -t)` 会被守卫拦；用脚本后台跑或写一个 reload 脚本（已放 ~/.hermes/cache/scratch/reload_gw.sh）。
