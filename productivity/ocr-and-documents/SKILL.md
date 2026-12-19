---
name: ocr-and-documents
description: "Extract text from PDFs/scans (pymupdf, marker-pdf)."
version: 2.3.2
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [PDF, Documents, Research, Arxiv, Text-Extraction, OCR]
    related_skills: [pdf, docx, powerpoint]
---

# PDF & Document Extraction

For DOCX: see the `docx` skill (create/edit) or use `python-docx` for structured reads.
For PPTX: see the `powerpoint` skill (full create/read/edit support).
For PDF manipulation (merge, split, forms, watermarks, creation): see the `pdf` skill.
This skill covers **text extraction from PDFs and scanned documents**, including **百度 OCR**、**macOS Vision 并行 OCR** 方案。

> **Coming from a `read_file` EXTRACTION COVERAGE WARNING?** `read_file` auto-converts local PDFs but reads the text layer only; the warning footer lists the pages that yielded no text (scanned images). For a handful of pages, render + vision is fastest: `pdftoppm -jpeg -r 150 -f N -l N file.pdf /tmp/page` then `vision_analyze` each image. For bulk OCR of many pages, use marker-pdf below (Step 2).

## Step 1: Remote URL Available?

If the document has a URL, **always try `web_extract` first**:

```
web_extract(urls=["https://arxiv.org/pdf/2402.03300"])
web_extract(urls=["https://example.com/report.pdf"])
```

This handles PDF-to-markdown conversion via Firecrawl with no local dependencies.

Only use local extraction when: the file is local, web_extract fails, or you need batch processing.

## Step 2: Choose Local Extractor

| Feature | pymupdf (~25MB) | marker-pdf (~3-5GB) |
|---------|-----------------|---------------------|
| **Text-based PDF** | ✅ | ✅ |
| **Scanned PDF (OCR)** | ❌ | ✅ (90+ languages) |
| **Tables** | ✅ (basic) | ✅ (high accuracy) |
| **Equations / LaTeX** | ❌ | ✅ |
| **Code blocks** | ❌ | ✅ |
| **Forms** | ❌ | ✅ |
| **Headers/footers removal** | ❌ | ✅ |
| **Reading order detection** | ❌ | ✅ |
| **Images extraction** | ✅ (embedded) | ✅ (with context) |
| **Images → text (OCR)** | ❌ | ✅ |
| **EPUB** | ✅ | ✅ |
| **Markdown output** | ✅ (via pymupdf4llm) | ✅ (native, higher quality) |
| **Install size** | ~25MB | ~3-5GB (PyTorch + models) |
| **Speed** | Instant | ~1-14s/page (CPU), ~0.2s/page (GPU) |

**Decision**: Use pymupdf unless you need OCR, equations, forms, or complex layout analysis.

If the user needs marker capabilities but the system lacks ~5GB free disk:
> "This document needs OCR/advanced extraction (marker-pdf), which requires ~5GB for PyTorch and models. Your system has [X]GB free. Options: free up space, provide a URL so I can use web_extract, or I can try pymupdf which works for text-based PDFs but not scanned documents or equations."

---

## pymupdf (lightweight)

```bash
pip install pymupdf pymupdf4llm
```

**Via helper script**:
```bash
python scripts/extract_pymupdf.py document.pdf              # Plain text
python scripts/extract_pymupdf.py document.pdf --markdown    # Markdown
python scripts/extract_pymupdf.py document.pdf --tables      # Tables
python scripts/extract_pymupdf.py document.pdf --images out/ # Extract images
python scripts/extract_pymupdf.py document.pdf --metadata    # Title, author, pages
python scripts/extract_pymupdf.py document.pdf --pages 0-4   # Specific pages
```

**Inline**:
```bash
python -c "
import pymupdf
doc = pymupdf.open('document.pdf')
for page in doc:
    print(page.get_text())
"
```

---

## marker-pdf (high-quality OCR)

```bash
# Check disk space first
python scripts/extract_marker.py --check

pip install marker-pdf
```

**Via helper script**:
```bash
python scripts/extract_marker.py document.pdf                # Markdown
python scripts/extract_marker.py document.pdf --json         # JSON with metadata
python scripts/extract_marker.py document.pdf --output_dir out/  # Save images
python scripts/extract_marker.py scanned.pdf                 # Scanned PDF (OCR)
python scripts/extract_marker.py document.pdf --use_llm      # LLM-boosted accuracy
```

**CLI** (installed with marker-pdf):
```bash
marker_single document.pdf --output_dir ./output
marker /path/to/folder --workers 4    # Batch
```

---

## Arxiv Papers

```
# Abstract only (fast)
web_extract(urls=["https://arxiv.org/abs/2402.03300"])

# Full paper
web_extract(urls=["https://arxiv.org/pdf/2402.03300"])

# Search
web_search(query="arxiv GRPO reinforcement learning 2026")
```

## Split, Merge & Search

pymupdf handles these natively — use `execute_code` or inline Python:

```python
# Split: extract pages 1-5 to a new PDF
import pymupdf
doc = pymupdf.open("report.pdf")
new = pymupdf.open()
for i in range(5):
    new.insert_pdf(doc, from_page=i, to_page=i)
new.save("pages_1-5.pdf")
```

```python
# Merge multiple PDFs
import pymupdf
result = pymupdf.open()
for path in ["a.pdf", "b.pdf", "c.pdf"]:
    result.insert_pdf(pymupdf.open(path))
result.save("merged.pdf")
```

```python
# Search for text across all pages
import pymupdf
doc = pymupdf.open("report.pdf")
for i, page in enumerate(doc):
    results = page.search_for("revenue")
    if results:
        print(f"Page {i+1}: {len(results)} match(es)")
        print(page.get_text("text"))
```

No extra dependencies needed — pymupdf covers split, merge, search, and text extraction in one package.

---

## Notes

- `web_extract` is always first choice for URLs
- pymupdf is the safe default — instant, no models, works everywhere
- marker-pdf is for OCR, scanned docs, equations, complex layouts — install only when needed
- Both helper scripts accept `--help` for full usage
- marker-pdf downloads ~2.5GB of models to `~/.cache/huggingface/` on first use
- For Word docs: `pip install python-docx` (better than OCR — parses actual structure)
- For PowerPoint: see the `powerpoint` skill (uses python-pptx)

---

## 图像 OCR：Vision 优先，百度交叉/兜底

**选型**：文字、bbox、点击坐标用 macOS Vision（`bin_ocr_bbox` 或 v2）；纯文字/模糊/多语言可用百度并行交叉；两者都只认字，不负责看图选选项，语义/图题交 VLM。Vision 离线、快、可出 bbox；百度有免费额度/网络依赖。

**为什么考试/点按路径不走百度**：`pad_exam.py`/`pad_quiz.py` 需要每个选项的 bbox/点击坐标，Vision 直接给；百度 basic 只给文字、无逐项坐标，多一层网络与额度 → 百度只在纯文字/多语言/模糊时交叉。所以 OCR 流程里看不到百度不等于没用（2026-12-18 用户实问）。

**入口**：
- `~/bin_ocr_bbox <image>` — v1 top1，快速。
- `~/bin_ocr_bbox_v2 <image> --top 3 [--no-correction] [--langs ...]` — 候选/纠错开关。
- `python3 ~/.hermes/scripts/vision_ocr.py <image> --top 3 --correction false --auto-scale` — 预处理 + auto 2x + ROI/分块，输出 `cx/cy`。
- `~/bin_ocr_bbox_auto <image>` — 考试默认（top3、关纠错、auto 2x、zh-Hans/en-US）。
- `python scripts/parallel_ocr.py` — 旧版字符数评分，只作粗略，不用于准确率判断。
- `.../hermes-vision-route/scripts/ocr_crosscheck.py` — 有参照转录时的并行交叉。

**流程**：
1. 需要 bbox/点按 → Vision；小字/低对比先 ROI 或 2x。auto 2x 只在 1x 平均置信度 < 0.5 时开，否则 1x；2x2 分块只给噪点/重复片段，干净页会拆行，不要默认。
2. 纯文字/多语言 → 百度交叉；用参照/CER 选，不用字符数。
3. 图片/图形/推理 → VLM；OCR 只给文本/坐标。
4. 考试流：`pad_quiz.py` 用 auto OCR、失败回退旧；`pad_exam.py` 正常走 `pq.ocr()`，`ocr_enh` 预先 2x 后用旧 binary（不要再给 v2 auto，否则双倍放大）。`pad_quiz` 答案来自 App 显示答案，`pad_exam` 来自 LLM；都不是独立知识库。
5. 若 App/系统可暴露文本+坐标（Accessibility/UI 树），优先用它；OCR 留给画布/图片。

**陷阱**：
- `topCandidates(3)` 常只返回一个候选，top3 不等于一定更准。
- 语言纠错可能把 A 改 R、0 改 O；选项/字母用关纠错，题干可开。
- 只合并重叠/相似 bbox；不要把同行片段追加到行尾，会把 A/B/C/D 顺序写乱。
- `bin_ocr_bbox_auto` 不是无脑更好：合成测试噪点 0.085 vs 2x2 分块 0.008，但干净页 2x2 0.051；按场景选。
- 合成 CER 不能外推实战；真实屏幕/字号/光照要重测。

**冒烟验证（2026-12-19，合成图实际跑）**：
- `~/bin_ocr_bbox_auto bench_clean.png` → 7 个 bbox（题干 + A/B/C/D 拆成 4 个独立选项），文本与 v1 一致；v1 把 `B. 14MPa C. 18MPa D. 20MPa` 合并成 1 行，auto 拆开后逐个点按更方便。
- `bench_noisy.png` → auto 8 项（多出孤立 `D.20MPa`），v1 7 项；auto 的 `B， 锚固...` 误出中文逗号，解析时只认 ASCII 逗号/空格。
- `vision_ocr.py --auto-scale` 输出与 `bin_ocr_bbox_auto` 同一 7 项，入口等价。
- 真实平板考试截图已由 VLM 读出题干/选项/UI；OCR 引擎 old vs auto 仍未在真页对比。

深度命令、分块阈值和基准见 `references/vision-ocr-v2.md`。

## 第三方 OCR API（OCR.space）

用户需要把图片/PDF 文本交给第三方云 OCR 时用（免费 500 请求/天/IP）：

- 脚本：`python3 ~/.hermes/scripts/ocrspace_ocr.py <image|pdf> [--engine 2|3] [--language auto] [--scale]`，输出 ParsedText；`--json` 给退出码/分页数/耗时。
- 请求：POST `https://api.ocr.space/parse/image` multipart；`OCREngine` 2 默认、3 再试更准；`language=auto` 处理混语言/竖排；`scale=true` 改善低分辨率扫描件。
- 额度：免费 500 请求/天/IP，超额与凭据无效都会失败，先读 `OCRExitCode`/`ErrorMessage`。

**陷阱**：
- python.org 系统 python3 缺 framework 证书，urllib 会 `CERTIFICATE_VERIFY_FAILED` 而 curl 正常 → 脚本必须用 `/etc/ssl/cert.pem` 建 SSL context（或设 `SSL_CERT_FILE`），别关证书校验。
- `E550: Invalid free API key` = 凭据无效/未激活/复制错，不是网络；先用 `apikey=helloworld` 测端点，再判断是凭据还是网络。
- 免费额度绑定 IP：换网络/代理后额度与凭据都要重测。
- 同名环境变量会遮蔽配置文件里的密钥：旧值或截断值存在时，改配置文件无效、仍报凭据无效。排查先 `env` 看同名变量长度（截断值明显更短），脚本应优先读配置文件、环境变量仅兜底；不要用 `export` 临时覆盖后以为改了配置。