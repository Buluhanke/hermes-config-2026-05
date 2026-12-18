# Vision OCR v2 — commands, variants, limits

Scope: macOS screenshot/screen-capture OCR with Apple Vision, plus Baidu cross-check. This is not VLM/image-question answering; use a vision model for semantics.

## When to use

- OCR a screenshot/screen capture where you need text, boxes/coordinates, or both.
- Choose Vision for speed/offline/bbox; use Baidu as cross-check or fallback for small text/multilingual/ambiguous glyphs.
- Do not use this for PDF text-layer extraction (use pymupdf), DOCX/PPTX structure, or image-question semantics (use a vision model).

## Files

- `~/bin_ocr_bbox` — v1 Swift Vision helper: top-1 text/bbox/conf, `.accurate`, zh-Hans/zh-Hant/en-US, language correction on.
- `~/bin_ocr_bbox_v2` — v2 helper: adds `--top N` (default 3), `--no-correction`, `--langs`; output items include `candidates[]`.
- `~/bin_ocr_bbox_auto` — exam wrapper: v2, top-3, correction off, `--auto-scale`, `zh-Hans,en-US`.
- `~/.hermes/scripts/vision_ocr.py` — Python wrapper: grayscale + autocontrast, scale 1/2/3, auto-scale, optional 2x2 tiling/ROI, overlap dedupe, construction term fixes (`铺固→锚固`, `错固→锚固`).
- `~/.hermes/scripts/bench_vision_ocr.py` — synthetic CER comparison for baseline/v2/auto/tiles.
- `~/.hermes/scripts/pad_quiz.py` — uses `bin_ocr_bbox_auto`; falls back to `bin_ocr_bbox` if it returns nothing.
- `~/.hermes/scripts/pad_exam.py` — normal OCR via `pq.ocr()`; `ocr_enh()` pre-scales 2x and deliberately uses the old binary so it does not double-scale.

## Commands

```bash
# quick v1
~/bin_ocr_bbox image.png

# v2 raw candidates
~/bin_ocr_bbox_v2 image.png --top 3 --no-correction

# wrapped preprocessing/auto-scale
~/bin_ocr_bbox_auto image.png

# explicit control
python3 ~/.hermes/scripts/vision_ocr.py image.png \
  --top 3 --correction false --auto-scale

# ROI / tiling / fixed scale
python3 ~/.hermes/scripts/vision_ocr.py image.png --roi 0,0,800,1200 --scale 2
python3 ~/.hermes/scripts/vision_ocr.py image.png --tiles 2x2 --scale 2

# benchmark
python3 ~/.hermes/scripts/bench_vision_ocr.py
```

`vision_ocr.py` output items keep `x/y/w/h/conf/text` and add `cx/cy`; `candidates[]` is available from v2. `pad_quiz.parse_options`/`pad_exam.parse_page` expect the item schema, not the raw candidates.

## Variant behavior

| Variant | Use | Notes |
|---|---|---|
| v1 top1 | quick text/bbox | old behavior; correction on |
| v2 top3 correction off | options/letters/numbers | correction can alter A/R, 0/O; top-3 often still returns only one candidate |
| v2 top3 correction on | prose/answer text | language correction may help wording, less safe for exact labels |
| auto-scale (default wrapper) | normal screen/OCR | probes 1x; if mean confidence >= 0.5 uses 2x, else 1x |
| 2x fixed | small text/clean pages | improves 铺/锚-style errors in synthetic test; can split or duplicate low-contrast lines |
| 2x2 tiles | noisy/duplicate-heavy pages | best on synthetic noisy case, but splits clean pages and can add fragments; not default |
| ROI | known option/stem region | fastest; needs coordinates or a detection pass |

Synthetic CER table (lower is better; 4 cases: clean/small/noisy/low-contrast):

| Case | v1 | auto (correction off) | 2x2 tiles |
|---|---:|---:|---:|
| clean | 0.008 | 0.000 | 0.051 |
| small | 0.000 | 0.000 | 0.085 |
| noisy | 0.119 | 0.085 | 0.008 |
| low-contrast | 0.017 | 0.000 | 0.025 |

Do not treat these as real-world accuracy. The auto heuristic is untested on a live exam screen; synthetic images have clean fonts/rendering.

## Integration rules

1. `pad_quiz.py` uses `bin_ocr_bbox_auto` for all OCR and falls back to `bin_ocr_bbox` when the new binary returns an empty list. Answer source is the app's displayed answer/“correct answer” text; it submits and reads `答对/答错` feedback.
2. `pad_exam.py` normal path uses `pq.ocr()` (auto). Its `ocr_enh()` pre-converts to grayscale, autocontrast, and 2x, then calls the **old** `bin_ocr_bbox`; do not point that helper at `bin_ocr_bbox_auto`, or the image is scaled twice.
3. `pad_quiz.py` answer source: app answer page. `pad_exam.py` answer source: DeepSeek/other LLM from OCR'd stem/options. Neither is a standalone answer/knowledge base; the app grades after submit.
4. If the exam app exposes text/bounds through Accessibility/UI automation (`uiautomator dump`, macOS Accessibility), prefer that for native text; use OCR for canvas/image-rendered content.

## Pitfalls

- `topCandidates(3)` frequently returns one candidate; top-3 is not a guaranteed accuracy win.
- `usesLanguageCorrection` can change option characters (`A`→`R`, `0`→`O`); disable for options/letters, enable for prose if needed.
- Merge only overlapping/similar boxes. Do not append a same-line fragment to the end of a longer line; it can reorder `A/B/C/D`. Fragment merging was removed for this reason.
- 2x2 tiling can split one option across tiles and duplicate `D.20MPa`-style fragments; merge only when boxes overlap/similar, not by order.
- `pad_exam.ocr_enh()` must use the old binary on its pre-2x image; using auto there double-scales.
- Baidu is cloud/quota/network dependent; do not make every tap depend on it. Use it as cross-check/fallback.
- Real screen capture can be black when the tablet is locked/asleep; capture only when the target page is visible.
- Synthetic CER is not evidence for a live exam; run one live question/page and compare old vs new before relying on it.