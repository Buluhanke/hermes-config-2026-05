---
name: pdf-video-ocr
description: "PDF 保格式翻译、截图/屏幕 OCR、视频字幕转写/烧录一体化。Use when 翻译 PDF、给视频加字幕/转写、截图 OCR、批量文档或视频处理"
version: 1.0.0
metadata:
  hermes:
    tags: [pdf, ocr, video, subtitle, batch]
---

# PDF / OCR / 视频字幕 一体化

一个入口管三类任务：PDF 翻译（保版面）、图像/屏幕 OCR（文字或点击坐标）、视频字幕（转写/翻译/烧录）。一个任务只走一条路线，多段流程按“输入 → 中间文件 → 输出”串，不要混工具。

## 第一步：任务分解（先定这 5 个，再选工具）

1. 输入：文件路径、类型、页数/时长/帧数
2. 输出：文本 / SRT / MP4 / HTML / PDF；是否烧录
3. 语言：源 → 目标（OCR 可 `auto`）
4. 范围：整本 / 选页 / 单段 / 关键帧
5. 交付：本地路径，或给用户（给路径 + 一行摘要）

对应关系（不要反着用）：

| 输入 | 目标 | 工具 | 输出 | 验收 |
|---|---|---|---|---|
| PDF | 保版面翻译 | pdf2zh | HTML/PDF/XML | 页数/文本非空 |
| 图像/屏幕 | 文字 | `~/bin_ocr_bbox_auto` | JSON/文本 | 关键词命中 |
| 图像/屏幕 | 点击坐标 | 同上（带 bbox） | JSON `cx/cy` | 框在目标区 |
| 视频 | 转写 | `videocaptioner transcribe` | SRT | 有语音时段数 > 0 |
| 视频 | 字幕翻译 | `videocaptioner subtitle` | SRT | 双语行完整 |
| 视频 | 烧字幕 | `process` / `synthesize` | MP4 | 时长/可播放/可提字幕 |
| 批量 | 同上 | `--dir` / 循环 | 目录 | 失败清单 |

## 第二步：环境检查（先跑这个）

```bash
python3 ~/.hermes/scripts/media_env_check.py
```

输出 PASS/WARN/FAIL + 修补命令；有 FAIL 就修完重跑再动手。覆盖：pdf2zh 版本与 3 个 pin、videocaptioner + httpx、OCR 二进制、ffmpeg/ffprobe、可选 MCP 握手（`--mcp`）。
检查会自动剔除 `PYTHONPATH`（Hermes 环境常把 3.14 venv 注入，导致 3.12 工具报 `numpy._core...` 错误）；你在别处直接跑工具时，用 `env -u PYTHONPATH <cmd>` 或先 `unset PYTHONPATH`。

## 第三步：执行（先 `<cmd> --help`，再跑）

OCR（默认 auto：top3、关纠错、auto 2x；要坐标用带 bbox 的）：

```bash
~/bin_ocr_bbox_auto img.png
python3 ~/.hermes/scripts/vision_ocr.py img.png --top 3 --correction false --auto-scale
~/bin_ocr_bbox img.png                      # v1 快速基线
python3 ~/.hermes/scripts/baidu_ocr.py img.png   # 百度，与 Vision 并行取更准（需 key）
```

PDF：

```bash
pdf2zh in.pdf -o out --lang-in en --lang-out zh
pdf2zh --dir ./pdfs -o out
pdf2zh --mcp            # MCP 工具：translate_pdf(file, lang_in, lang_out)
```

视频：

```bash
videocaptioner doctor
videocaptioner transcribe in.mp4 -o out.srt --asr bijian
videocaptioner subtitle in.srt --translator bing --target-language en -o out.srt
videocaptioner process in.mp4 --target-language en --subtitle-mode hard -o out.mp4
videocaptioner synthesize in.mp4 -s out.srt -o burned.mp4
```

批量：PDF 用 `--dir`；视频逐个循环，失败继续并记入失败清单，最后统一回报。

## 第四步：验收（不能只看 exit 0）

- PDF：输出存在、页数/节点数与原文对应、抽取文本非空
- OCR：关键词命中（题干/选项/数字）、bbox 落在目标区、低置信度复查
- SRT：有语音时段数 > 0、时间单调、无空段
- MP4：时长近似原片、ffprobe 可读、可提取字幕
- 交付：给路径 + 一行（语言/页数/时长/段数/大小），不贴日志

## 已知坑（先查再碰）

- pdf2zh 1.9.11 **不支持** `--ultrafast`（会报 unrecognized arguments）
- 免费翻译接口按 IP 拦：Google 429、Bing 403；需要自备 key/服务（DeepL或 OpenAI/DeepSeek 兼容）
- 装/重装 pdf2zh 必须补 3 个 pin，否则 ImportError（见 `pdf2zh` 技能）
- videocaptioner 无 LLM key 可能跳 AI 环节；无声视频 `transcribe` 0 段属正常
- OCR：top3 常只返回 1 个候选；纠错会改 A/R/0/O；auto 2x 只在 1x 置信 < 0.5 时开；2x2 不默认（干净页会拆行）
- 别为了"更好"换 OCR 引擎：系统 Vision 是底子，v2 只是它加预处理/多候选/去重

## 视觉：看见 / 看清 / 看懂

- 配置（只用于图像，不改主模型）：`auxiliary.vision` = gemini / gemini-3.1-flash-lite，fallback 2.5-flash。实测平板考试截图可读出题干、选项与 UI（剩余时间 01:39:33、3/74、上/下一题）。
- 看见：发原图/原分辨率（PDF 渲染 150–200dpi，别发缩小图）；APP/安卓优先 `uiautomator dump` 取文本+坐标；浏览器用 CDP 截图。
- 看清：小字/低对比先裁剪+2x/增强对比；Vision OCR 与百度并行取更准；模型读错细字时以 OCR/UI 树为准。
- 看懂：VLM 负责语义/图表/布局/判断，OCR 只给文本与坐标；不确定标 `[不清]`，不编；关键结论交叉验证。
- 坑：图像路由若指付费模型会 404（余额）；NVIDIA free VL 偶发 503；别用 text 描述器绕过原生视觉。

## 相关技能

`ocr-and-documents`（OCR 深度与基线）、`pdf2zh`（安装/pin/MCP）、`videocaptioner`（命令/免费付费/陷阱）、`hermes-vision-route`（视觉模型路由）。