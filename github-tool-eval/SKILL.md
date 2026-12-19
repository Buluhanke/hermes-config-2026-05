---
name: github-tool-eval
description: "判断 GitHub 项目能否装调用：技能、CLI、MCP，还是只能 GUI 自动化。"
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [github, tooling, evaluation, install]
---

# GitHub 项目能否装调用

先分类，再选装法；看到 SKILL.md 不等于能当用户技能用。

## When to Use

用户问一个或一批 GitHub 项目能不能装、能不能直接调用、要不要装成技能；评估某个工具链可不可信。先分类再动手，别先装后猜。

## 判断顺序

1. **Hermes 技能**：仓库是否有 `SKILL.md` 且 frontmatter 含 `name`/`description`。常见路径：根、`.claude/skills/<name>/`、`skills/<name>/`、`.agents/skills/<name>/`。只有 Claude Code 格式（`allowed-tools`）的，改前缀后再搬，逐项看字段；`.agents/skills/` 里的新功能/release 流程通常是开发技能，不面向用户，不要装。
2. **CLI**：README 安装段 + 实际 `--help`。命令名常与仓库名不同（VideoCaptioner → `videocaptioner`）。装法按包管理器：`uv tool install --python 3.12 <pkg>`、`brew install`、`pipx`；要求 <3.13 的包别用系统 3.14。
3. **MCP 服务器**：README/源码有 `--mcp`、STDIO 或 SSE。能 MCP 就优先配 MCP，比包一层 skill 更直接。
4. **GUI 应用**：无 CLI 就只能开应用自动化（computer-use）或走控制协议（OBS 28+ 内置 WebSocket 4455；Cryptomator 另有 `cryptomator/cli`）。
5. **本地已装**：`command -v`；装了不等于能用，`--version`/`--help`/`doctor` 加一个真小样本跑通才算。

## 探针（先扫代码，不只看 README）

```bash
gh api repos/O/R/git/trees/HEAD?recursive=1 --jq '.[].path' \
  | grep -E '(^|/)(SKILL\.md|skills/[^/]+/SKILL\.md|\.claude/skills/[^/]+/SKILL\.md)$'
gh api repos/O/R/readme -H Accept:application/vnd.github.raw \
  | grep -iE 'pip install|brew install|uv tool|npm install|docker run|--mcp|\bcli\b'
```

再 `command -v <cmd>` 与 `<cmd> --help`；MCP 能发一次 initialize 才算可用。

## 陷阱

- **名字常对不上**：用户给的 VideoCaptioneer 404，实仓是 `WEIFENG2333/VideoCaptioner`，命令是 `videocaptioner`。先搜再装，别装错地址。
- **技能可能藏在子目录/开发分支**：`.agents/skills/*` 多为开发流程（UI 改动、release），不是用户工具技能。
- **安装成功 ≠ 可用**：依赖缺项常在启动才报（httpx、bitstring、mcp 版本）。装完必须跑一次真实命令或 MCP 握手。
- **uv tool 走隔离 env**：缺运行时依赖用 `uv pip install --python ~/.local/share/uv/tools/<tool>/bin/python <pkg>`，别全局 pip。
- **GUI 无 CLI**：先找控制协议/导出接口，再决定自动化；不要假装能 CLI 调用。
- **404/改名/私有化**：先确认仓库存在再看 Stars/更新，别沿用旧链接。

## 输出

给一张表：仓库 | 是否 skill | 装法 | 调用方式 | 现状（已装/未装/需密钥）。开头先下结论：能直接调 / 需装 / 只能自动化。