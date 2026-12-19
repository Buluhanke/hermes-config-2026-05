---
name: videocaptioner
description: "视频字幕/转写/翻译/烧录（VideoCaptioner）。Use when 给视频加字幕、视频转录、字幕翻译、批量处理视频、下载在线视频"
version: 1.0.0
metadata:
  hermes:
    tags: [video, subtitle, asr, transcription]
---

# VideoCaptioner（videocaptioner）

语音转写 → 断句/优化 → 翻译 → 烧录（ASS/圆幕），可下载 YouTube/B 站等视频。

## 安装状态（已装）

- `videocaptioner` / `videocaptioner-gui` 在 `~/.local/bin`（uv tool，Python 3.12，1.4.2）
- 补装 httpx（否则启动报 `No module named 'httpx'`）：
  ```bash
  uv pip install --python ~/.local/share/uv/tools/videocaptioner/bin/python httpx
  ```
- 依赖 ffmpeg/ffprobe（本机 `/opt/homebrew/bin` 已有）。

## 用法

```bash
videocaptioner doctor
videocaptioner transcribe in.mp4 -o out.srt --asr bijian
videocaptioner subtitle in.srt --translator bing --target-language en -o out.srt
videocaptioner process in.mp4 --target-language en --subtitle-mode hard -o out.mp4
videocaptioner synthesize in.mp4 -s out.srt -o burned.mp4
videocaptioner download "https://www.youtube.com/watch?v=XXX" -o out.mp4
videocaptioner config show
videocaptioner config set llm.api_key <key>
videocaptioner gui
```

先跑 `videocaptioner <command> --help`，参数以它为准（版本会变）。

## 实测

- `--version` 1.4.2；`doctor` 全部 OK（Python 3.12.13 / ffmpeg / ffprobe / 默认 ASR bijian）。
- `transcribe` 跑通：短测试视频 → exit 0 生成 SRT（无语音时 0 段，属预期）。
- `doctor` 若提示无 LLM key、无配音预设/配音 key、yt-dlp 偏旧、config 未初始化：前三项不影响免费转写/翻译/烧录，最后一步跑 `config init` 或 `config set` 补；要 AI 润色/LLM 翻译/配音再配 key。

## 免费 vs 付费

- 免费：`bijian`/`jianying` 识别、`bing`/`google` 翻译（无需 Key）。
- 需要 Key：AI 润色/断句、LLM 翻译、配音（`llm.api_key`、`dubbing.api_key`）。

## 陷阱

- 无 LLM key 时跑 `process` 可能失败或跳过 AI 环节；纯免费流程显式 `--asr bijian --translator bing`，并按 `--help` 关掉 AI 润色/断句。
- `yt-dlp` 警告：在线下载可能失败，`brew upgrade yt-dlp`。
- 若报 `numpy._core...`/pydantic 错误：多半是 `PYTHONPATH` 指向 3.14 venv → `unset PYTHONPATH` 或 `env -u PYTHONPATH videocaptioner ...`。
- GUI 占用界面/字体，批处理优先 CLI。