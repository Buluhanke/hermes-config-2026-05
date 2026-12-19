---
name: hermes-vision-route
description: "Use when Hermes 看图片/视觉方案。修复原生视觉路由并实测。"
triggers:
  - 看图片 视觉方案 最优
  - vision_analyze 看不清/走描述路径
  - auxiliary.vision 配置
---

# Hermes 视觉路由最优方案

## 铁律
1. 主模型支持 vision 且能稳定拿到可用额度时走原生像素：`agent.image_input_mode: auto`，且 `auxiliary.vision` 不显式（provider=auto、model 空）。
2. 但留空 + auto 时，路由可能挑到主提供商的付费视觉模型：欠费就 404，看图直接失效。显式指向一个**支持 vision**的可用多模态模型（本机实测 gemini-3.1-flash-lite，可配 fallback 2.5-flash）才稳定；只有指向纯文本模型才会走描述/文本路径。设模型名本身不等于走文本路由，别以旧规则清空。
3. 主模型不换、不绑定；只配图像专用路由与 fallback，遵守「给什么模型就用什么模型」。
4. 修复后必须实测：`scripts/verify_vision_route.py` 输出 `route: native`，再用 `vision_analyze` 读含 19px 小字的图并逐字核对。

## 2026-11 全网结论（数据带日期）
- LMArena Vision 2026-11-19：Claude Fable 5 (High) 1325 #1，OCR 1336、图表 1354。
- Roboflow Vision Evals 2026-11-19：Gemini 4 Neon 91.0%（计数/OCR/推理第一），Carbon 89.4% $0.0061/样本，GPT-6.2 Sol 90.3% $0.0059/样本。
- MMMU-Pro 2026-11-22：GPT-6.2 Astra 89.5 #1；ScreenSpot-Pro：GPT-6 Astra 92.7。
- 文档 OCR：Qianfan-OCR 4B（OmniDocBench v1.5 93.12、OCRBench 880、KIE 87.9）；PaddleOCR-VL-1.6 96.34、TeleOCR 96.91；表格/图表 OCRia-1（表格 91.5、图表 85.1）。
- 小字失效原因：服务先缩图（arXiv 2611.22709）；用 `vision_analyze(region=[x1,y1,x2,y2])` 原图坐标裁剪放大。

## 本机凭据现状（2026-11-26 实测）
- OpenRouter 免费 key：Google/Claude 模型 403 地区限制、Qwen 402；只可试 `nvidia/nemotron-3.5-super-vl:free`。
- Nous Portal：付费模型 404 余额不足；免费 vision 模型 `tencent/hy4-flash:free` 可用（实测 11.7s 全字准确）。
- Gemini 直连 key：gemini-2.5-flash / gemini-3.1-flash-lite 可用；Gemini 4 系列 429 配额不足。
- 百度 OCR `~/.hermes/scripts/baidu_ocr.py`：可读中文但 ×→X、¥→￥，仅作交叉核对，精确符号用 VLM。

## 精度基准（2026-11-26 实测，7 行 40→8px 混合中英数字符号）
- hy4-flash 原生：7.7s，逐字精确 5/7、归一化 7/7、CER 0.0，8px 中文/数字全对；差异仅空格与 ¥/￥。
- Gemini-3.1-flash-lite 备用：6.3s，精确 5/7、归一化 6/7、CER 0.006；8px 把「末」读成「未」；4x 裁切放大后读对。
- 百度 general_basic：2.2s，CER 0.078，¥→￥、×丢失、10px「重量→五量」、8px 数字缺位；accurate_basic 无权限（error 6）。仅做交叉核对。
- 结论：干净图上 8px 是原生视觉可靠下限；小字/压缩图先 `vision_analyze(region=...)` 裁切放大再读。

## OCR 交叉核对（macOS Vision + 百度，恢复原并行方案）
本机仍有 `~/.hermes/scripts/macos_vision_ocr.swift`（Vision 框架，离线）和百度 OCR；`ocr-and-documents` 技能里的 `parallel_ocr.py` 是旧版（顺序调用、按字数+10 评分）。

最优组合：原生 VLM 读语义与精确符号；需要逐字文本时，跑 `scripts/ocr_crosscheck.py <图> --reference <VLM转录>`，两引擎并行、以 VLM 转录为参照选更准者；无参照时回退启发式（Vision +10）。

实测（7 行 40→8px）：原生 VLM CER 0.0；macOS Vision CER 0.043（×→✕、±→土、12px 以下相似字错）；百度 CER 0.078（¥→￥、五量/徵峰、数字缺位）。截图上 Vision 读到正确 PID 33837，百度读成 PD33837。有 VLM 参照时脚本选 Vision（相似度 0.9568 vs 0.9222）。

```bash
python3 ~/.hermes/skills/hermes-vision-route/scripts/ocr_crosscheck.py <图片> --reference <vlm转录.txt>
```

### OCR/VLM 分工与免费模型可靠性（补充）
- 百度 OCR 是 OCR 引擎，不是 VLM：只认字/部分结构，不做图片理解/选项推理；`bin_ocr_bbox` 给 bbox/坐标，百度 basic 主要给文字，不适合逐项点击。默认文本+坐标用 Apple Vision（离线、约 0.35s/张、bbox），百度并行/兜底；纯文字、模糊/小字/多语言时百度可能更好，冲突再用 VLM/人工。
- 实测（小样本、40→8px 混合中英数）：Vision CER 0.043，百度 0.078；Vision 更准但不是压倒性，也不保证所有字号/语言/竖排/表格。干净图 8px 是原生 OCR 可靠下限；小字/压缩图先 `region` 裁切/2x 再读，别拿整图平均数外推。
- 免费 VLM 随时可能 429/503/404/限额，不能当关键路径唯一依赖。文本/坐标用离线 OCR；语义/图片题可多路试探（GLM-4.6V-Flash、Gemini 3.8、Nemotron 等）取先返回且格式合法，关键题准备付费/人工兜底；不给 Hermes 主模型绑定/自动切。
- 本地模型：用户当前不装本地模型；PaddleOCR-VL-1.6 等本地部署属于新增模型，默认不加，除非用户明确同意。不要因为“更强”就引入本地模型。
- 微信/屏幕：Hermes 不能调微信内部“识别”API；抓屏（ADB `screencap`/scrcpy）或拉已存截图，用自己的 Vision/Baidu/VLM 识别；跨设备剪贴板不可靠。云端 OCR/VLM 会外发数据，敏感内容优先本地 Vision。

## 托管 OCR 提供商

- 云端 OCR 走脚本化接入：配置在本地、脚本内读取、批处理前用已知文本做冒烟测试；凭据不进入对话或命令行。
- 它只给纯文本，不给布局/表格结构；要结构化输出别指望它。

## 修复命令
```bash
hermes config set auxiliary.vision.provider gemini
hermes config set auxiliary.vision.model gemini-3.1-flash-lite
hermes config set auxiliary.vision.fallback_chain '["provider: gemini, model: gemini-3.1-flash-lite", "provider: gemini, model: gemini-2.5-flash", "provider: openrouter, model: nvidia/nemotron-3.5-super-vl:free"]'
HERMES_DISABLE_LAZY_INSTALLS=1 ~/.hermes/hermes-agent/.venv/bin/python ~/.hermes/skills/hermes-vision-route/scripts/verify_vision_route.py
```
看图报 404 insufficient credits 时先 `hermes config get auxiliary.vision`：model 为空或指向付费主提供商就是路由问题，显式设可用多模态模型即可；不是图片坏了。网关内不能 HUP/restart 自己（守卫拦截），到外部终端跑 `hermes gateway restart`。

## 验证脚本
见 `scripts/verify_vision_route.py`；输出 `route: native` 才算修好。再用含小字测试图（¥/×/校验码/19px 字）走 `vision_analyze` 逐字核对。
