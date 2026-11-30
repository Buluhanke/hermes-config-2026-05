---
name: obscura-headless-browser
description: "Obscura 无头浏览器实测配方。Use when 用 Obscura 抓取或排查其失败。"
version: 1.0.0
author: Hermes Agent
license: Apache-2.0
metadata:
  hermes:
    tags: [browser, rust, scraping, cdp, mcp]
    related_skills: [browser-routing, browser-cdp-control]
---

# Obscura 实测配方（v0.2.7, 2026-11-30 本机实测）

## When to Use
要用 Rust 轻量无头浏览器做抓取/AI 代理浏览、或 Obscura 在本机 OpenClash 环境抓取失败时用本配方。

## 事实基线
- 仓库 github.com/h4ckf0r0day/obscura，Apache-2.0，~3.8 万 star，最新版 v0.2.7。
- Rust + 内嵌 V8 + CDP 子集 + 自带渲染引擎（v0.2.0 起无需 Chromium）+ 内置 MCP server。
- 实测数字（本机 arm64 macOS）：冷启动 10-20ms（本地页）/ 峰值 RSS 无渲染 30.8MB、stealth 32.5MB、**渲染截图 46.4MB**。官方 30MB 数字属实但仅对应无渲染路径。
- 隐身指纹实测生效：navigator.webdriver=false、UA Chrome 145、Function.prototype.toString 返回 native code、uaData 为 object。
- MCP stdio `obscura mcp` 实测 38 个工具（README 只列 14 个）。
- 并发 scrape 20 页/concurrency 10 本地 0.81s。

## 本机专属坑（必记）
**OpenClash fake-ip-tun 把境外域名解析到 198.18.x.x 保留段，Obscura 的 SSRF 防护会全部拦截**，报错 `dns error: SSRF blocked: '<domain>' resolves to forbidden address 198.18.x.x`。百度等 .cn 走直连真实 IP 不受影响。
解法：所有 fetch/serve 加 `--proxy http://192.168.8.1:7890`（路由 OpenClash 混合口，实测可抓 Google/Wikipedia）。不要试图关 SSRF 防护。

## 关键用法
- 下载：`https://github.com/h4ckf0r0day/obscura/releases/download/v0.2.7/obscura-aarch64-macos-stealth.tar.gz`，SHA256 `3b05ebcd4755a325be224992fad6a038d86f7e5ab483e4c781f14de06cab973f`。release CDN 直连约 2-3MB/s，支持 curl -C - 续传。
- stealth 是构建时特性：必须下 `-stealth` 变体才有 TLS 伪装 + 3520 域名拦截。
- 启动 CDP：`obscura serve --port 19229 --allow-private-network`。**`--port` 必须放在 `serve` 子命令后**，放全局位会被忽略并落到默认 9222。
- CDP 驱动必须先 browser ws 连 `/devtools/browser` → `Target.createTarget` → `Target.attachToTarget(flatten:true)` 拿 sessionId → 带 sessionId 发 Runtime/Page 命令。直接连 page ws 发命令报 `No page`。
- 抓 localhost 必须加 `--allow-private-network`（默认 SSRF 拦截）。
- macOS 无 `timeout`/`gtimeout`，用 `perl -e 'alarm 20; exec @ARGV' ...` 兜底。

## 边界
- 不破 Cloudflare 交互验证 / DataDome / Akamai / CAPTCHA / IP 限速。
- Playwright/Puppeteer 通过 CDP 子集连接，非完全替代；WPT 核心 83.3%，长尾 CSS/媒体/GPU 合成与 Chromium 有差异。
- **1688 找品不适用**：无登录态且 stealth 过不了反爬，继续用 9333 常驻 Chrome。
