---
name: pdf2zh
description: "PDF 保格式翻译（pdf2zh/PDFMathTranslate）。Use when 翻译 PDF、论文公式表格保留排版、批量翻译目录、MCP 调用翻译"
version: 1.0.0
metadata:
  hermes:
    tags: [pdf, translation, mcp, babeldoc]
---

# pdf2zh（PDFMathTranslate）

保排版翻译 PDF：公式/表格/多栏保留，输出 HTML/PDF/XML；另有 MCP 模式。

## 安装与修复（本机已装）

`pdf2zh` 在 `~/.local/bin/pdf2zh`（uv tool，Python 3.12）。还没装时：

```bash
uv tool install --python 3.12 pdf2zh
```

装/重装后必须补三个 pin（装在工具自己的环境里），否则导入直接报错：

```bash
uv pip install --python ~/.local/share/uv/tools/pdf2zh/bin/python \
  "tencentcloud-sdk-python-tmt==3.1.121" "bitstring==4.2.1" "mcp<2"
```

- 新版 tencentcloud 去掉 `TextTranslateRequest` → `ImportError`
- 新版 bitstring 去掉 `BitStream` → `ImportError`（babeldoc 依赖）
- mcp 2.x 把 FastMCP 改名 MCPServer，pdf2zh 老版用不了 → 需 `mcp<2`

验证：`pdf2zh --version` 正常；MCP 模式发 initialize 会返回 serverInfo。

## 用法

```bash
pdf2zh doc.pdf -o out --lang-in en --lang-out zh
pdf2zh doc.pdf -o out -s deepl -li en -lo zh
pdf2zh --dir /path/to/pdf -o out          # 批量
pdf2zh -p 1-3 doc.pdf -o out              # 选页
pdf2zh -i                                 # GUI
pdf2zh --mcp                              # MCP STDIO 模式（可接 Hermes/其他 MCP 客户端）
pdf2zh --mcp --sse                        # HTTP/SSE 模式，端口看日志
```

常用：`-t 4` 并发、`--skip-subset-fonts`、`--ignore-cache`、`--config`、`--prompt`；完整列表 `pdf2zh --help`。先用一个小 PDF 走通，再批量或 `--dir`。

## 实测

- `--help` 正常；英文测试 PDF 可正常解析/转换。
- 免费公开翻译接口被本机 IP 拦：Google 429（/sorry 验证页）、Bing 403。要真正出译文，换自备服务（DeepL key，或 OpenAI/DeepSeek 兼容接口），别假设免费接口能用。
- 首次运行可能较慢（模型/缓存），看 `~/.cache/huggingface` 与 `~/.cache/pdf2zh`。

## MCP

`pdf2zh --mcp` 启动 STDIO MCP 服务器（本机已实测 handshake 成功），暴露 1 个工具：

- `translate_pdf(file, lang_in, lang_out)` — file 必须是绝对路径，语言码按 Google 翻译码（lang_in 可用 `auto`）

`--mcp --sse` 开 HTTP/SSE。接 Hermes 时把 MCP 服务器的 command 指向 `~/.local/bin/pdf2zh`，args 含 `--mcp`；工具 `translate_pdf` 的 `file` 必须是绝对路径，`lang_in` 用 Google 翻译码（可 `auto`）。

## 陷阱

- 当前版本不支持 `--ultrafast` 时会报 `unrecognized arguments`；README 可能写了更新版/分支，别用该参数。
- 429/403 是服务端限流/拦截，退避或换 key/服务，别高频重试。
- 若报 `numpy._core._multiarray_umath`/pydantic 错误：环境里常有 `PYTHONPATH` 指向 3.14 venv → `unset PYTHONPATH` 或 `env -u PYTHONPATH pdf2zh ...`；检查脚本会自动剔除。
- 输出与缓存复用：翻译结果有缓存，改文本/参数不出结果时用 `--ignore-cache`。