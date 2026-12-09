---
name: scrapling
description: "Scrapling爬虫 网页转干净Markdown隐身浏览器。Use when 抓网页转Markdown或反爬站点"
version: 1.2.0
author: FEUAZUR
license: MIT
platforms:
- linux
- macos
- windows
- docker
metadata:
  hermes:
    tags:
    - Web Scraping
    - Browser
    - Cloudflare
    - Stealth
    - Crawling
    - Spider
    - Scrapy
    related_skills:
    - crawl4ai
    - duckduckgo-search
    - domain-intel
    homepage: https://github.com/D4Vinci/Scrapling
prerequisites:
  commands:
  - scrapling
  - python
  note: 'Verified 2026-12: upstream 108k stars, actively maintained. Local install: scrapling 0.4.7 (system Python 3.14, CLI on PATH, `scrapling extract get` smoke-tested). The `scrapling-mcp` shortcut needs >=0.4.13; on 0.4.7 run `scrapling mcp`. Do NOT assume it is superseded by Crawl4AI — Scrapling = adaptive fetch + spider + MCP server; Crawl4AI = LLM-oriented Markdown extraction.'
triggers:
- Use when scrapling
trigger_type: general
---

# Scrapling

[Scrapling](https://github.com/D4Vinci/Scrapling) is a web scraping framework with anti-bot bypass, stealth browser automation, and a spider framework. It provides four fetching strategies (HTTP, dynamic JS, stealth/Cloudflare, Scrapy bridge), a full CLI, a 17-tool MCP server for AI agents, and an official Agent Skill. Verified Dec 2026: 108k stars on GitHub, actively maintained.

**This skill is for educational and research purposes only.** Users must comply with local/international data scraping laws and respect website Terms of Service.

## When to Use

- Scraping static HTML pages (faster than browser tools)
- Scraping JS-rendered pages that need a real browser
- Bypassing Cloudflare Turnstile or bot detection
- Crawling multiple pages with a spider
- Bridging Scrapy projects with Scrapling's adaptive fetchers
- When the built-in `web_extract` tool does not return the data you need
- An AI agent needs MCP tools: persistent browser session, screenshots, network history, saved login state
- TLS-fingerprint blocking on static pages — `Fetcher` with `impersonate='chrome'` passes with no browser launch
- Multi-page crawl with pause/resume, sitemap-driven discovery, or ready-made spider templates
- The API calls behind the page matter more than the rendered content — capture them (`record_requests`)

> **vs Crawl4AI**: Crawl4AI excels at LLM-oriented Markdown extraction. Scrapling excels at adaptive multi-strategy fetching, spider crawling, and Scrapy integration. Use both — they are complementary, not substitutes.

## Hermes Routing Ladder (run top-down, stop at first rung that returns data)

1. **L0 ordinary pages:** `web_extract` / defuddle. Done when Markdown contains the target content.
2. **L1 static but blocked:** `Fetcher` / `scrapling extract get --impersonate 'chrome'` — TLS impersonation, no browser process. Done when the page returns the site's real records: a strict selector yields the expected count AND every record carries its data field (price/date/link). Not merely HTTP 200 or a non-empty selector — soft-blocked pages satisfy both.
3. **L2 JS-rendered:** `scrapling extract fetch` / `DynamicFetcher` with `wait_selector` + `network_idle`. Browser-backed — in Hermes this rung goes through `cdp_url` to an already-running resident browser, never a freshly launched headless instance (user iron law; the 1688 exception reuses the resident 9333 instance). Close every tab/session opened.
4. **L3 anti-bot:** `StealthyFetcher.solve_cloudflare=True` or the MCP stealth tools, same `cdp_url` gate as L2. Expect +5–15s per page.
5. **Login-state work** (orders, chat, dashboards): stay on the resident-browser CDP route, not Scrapling — a fresh Scrapling browser has no login state.

## Installation

```bash
pip install "scrapling[all]"
scrapling install
```

Minimal install (HTTP only, no browser):
```bash
pip install scrapling
```

With browser automation only:
```bash
pip install "scrapling[fetchers]"
scrapling install
```

With Docker (no browser install needed):
```bash
docker pull d4vinci/scrapling
```

## Quick Reference

| Approach | Class | Use When |
|----------|-------|----------|
| HTTP | `Fetcher` / `FetcherSession` | Static pages, APIs, fast bulk requests |
| Dynamic | `DynamicFetcher` / `DynamicSession` | JS-rendered content, SPAs |
| Stealth | `StealthyFetcher` / `StealthySession` | Cloudflare, anti-bot protected sites |
| Spider | `Spider` | Multi-page crawling with link following |
| MCP server | `scrapling mcp` | AI agent calls fetch/session/screenshot/network tools directly |

## CLI Usage

### Extract Static Page

```bash
scrapling extract get 'https://example.com' output.md
```

With CSS selector and browser impersonation:

```bash
scrapling extract get 'https://example.com' output.md \
  --css-selector '.content' \
  --impersonate 'chrome'
```

### Extract JS-Rendered Page

```bash
scrapling extract fetch 'https://example.com' output.md \
  --css-selector '.dynamic-content' \
  --disable-resources \
  --network-idle
```

`--ai-targeted` (on `get` and `fetch`): extract only main content and sanitize hidden elements for AI consumption — prefer it whenever the output feeds an LLM. `extract fetch` also accepts `--block-ads`, `--dns-over-https`, and `--real-chrome` (launch an installed Chrome instead of the bundled Chromium).

### Extract Cloudflare-Protected Page

```bash
scrapling extract stealthy-fetch 'https://protected-site.com' output.html \
  --solve-cloudflare \
  --block-webrtc \
  --hide-canvas
```

### POST Request

```bash
scrapling extract post 'https://example.com/api' output.json \
  --json '{"query": "search term"}'
```

### Output Formats

The output format is determined by the file extension:
- `.html` -- raw HTML
- `.md` -- converted to Markdown
- `.txt` -- plain text
- `.json` / `.jsonl` -- JSON

## MCP Server (for AI agents, incl. Hermes)

Install the AI extra once: `pip install "scrapling[ai]"` then `scrapling install` for browser deps. Start stdio (default, local only):

```bash
scrapling mcp            # <=0.4.13 local install
scrapling-mcp            # >=0.4.13 shortcut
```

Streamable HTTP needs auth — set `SCRAPLING_MCP_AUTH_TOKEN` in the env and never pair `--no-auth` with `--host 0.0.0.0` outside a trusted network:

```bash
scrapling mcp --http --port 8000   # token from SCRAPLING_MCP_AUTH_TOKEN
```

17 tools, grouped:

- **One-shot:** `make_request` (HTTP any method + impersonation), `browser_fetch_once` (stealth JS render, closes its own browser)
- **Sessions:** `browser_open` / `open_request_session` / `close_session` / `list_sessions` — always `close_session` when done
- **Browser state:** `browser_save_state` / `browser_load_state` (`.json` files inside `SCRAPLING_STATE_DIR`; the env var is read once at import, set it before starting the server)
- **Fetch/extract:** `browser_fetch`, `session_make_request`, `browser_extract` (snapshot/HTML/Markdown/text, `main_content_only` default cleans hidden prompt-injection content)
- **Act/see:** `browser_actions` (fill/click/drag/dialogs/wait chained in one call), `browser_evaluate`, `browser_screenshot`, `browser_observe`
- **Network history:** `browser_network_requests` / `browser_network_request` — inspect recorded API calls and bodies without re-fetching; read what you need before closing the session
- Remote browsers: pass a `cdp_url` to `browser_open` to drive an already-running browser and keep its login state; `SCRAPLING_EXECUTABLE_PATH` points browser fetchers at a custom Chromium build

Generic client config (use the full path from `which scrapling`):

```json
{"mcpServers": {"ScraplingServer": {"command": "scrapling", "args": ["mcp"]}}}
```

## Python: HTTP Scraping

### Single Request

```python
from scrapling.fetchers import Fetcher

page = Fetcher.get('https://quotes.toscrape.com/')
quotes = page.css('.quote .text::text').getall()
for q in quotes:
    print(q)
```

### Session (Persistent Cookies)

```python
from scrapling.fetchers import FetcherSession

with FetcherSession(impersonate='chrome') as session:
    page = session.get('https://example.com/', stealthy_headers=True)
    links = page.css('a::attr(href)').getall()
    for link in links[:5]:
        sub = session.get(link)
        print(sub.css('h1::text').get())
```

### POST / PUT / DELETE

```python
page = Fetcher.post('https://api.example.com/data', json={"key": "value"})
page = Fetcher.put('https://api.example.com/item/1', data={"name": "updated"})
page = Fetcher.delete('https://api.example.com/item/1')
```

### With Proxy

```python
page = Fetcher.get('https://example.com', proxy='http://user:pass@proxy:8080')
```

## Python: Dynamic Pages (JS-Rendered)

For pages that require JavaScript execution (SPAs, lazy-loaded content):

```python
from scrapling.fetchers import DynamicFetcher

page = DynamicFetcher.fetch('https://example.com', headless=True)
data = page.css('.js-loaded-content::text').getall()
```

### Wait for Specific Element

```python
page = DynamicFetcher.fetch(
    'https://example.com',
    wait_selector=('.results', 'visible'),
    network_idle=True,
)
```

### Disable Resources for Speed

Blocks fonts, images, media, stylesheets (~25% faster):

```python
from scrapling.fetchers import DynamicSession

with DynamicSession(headless=True, disable_resources=True, network_idle=True) as session:
    page = session.fetch('https://example.com')
    items = page.css('.item::text').getall()
```

### Custom Page Automation

```python
from playwright.sync_api import Page
from scrapling.fetchers import DynamicFetcher

def scroll_and_click(page: Page):
    page.mouse.wheel(0, 3000)
    page.wait_for_timeout(1000)
    page.click('button.load-more')
    page.wait_for_selector('.extra-results')

page = DynamicFetcher.fetch('https://example.com', page_action=scroll_and_click)
results = page.css('.extra-results .item::text').getall()
```

## Python: Stealth Mode (Anti-Bot Bypass)

For Cloudflare-protected or heavily fingerprinted sites:

```python
from scrapling.fetchers import StealthyFetcher

page = StealthyFetcher.fetch(
    'https://protected-site.com',
    headless=True,
    solve_cloudflare=True,
    block_webrtc=True,
    hide_canvas=True,
)
content = page.css('.protected-content::text').getall()
```

### Stealth Session

```python
from scrapling.fetchers import StealthySession

with StealthySession(headless=True, solve_cloudflare=True) as session:
    page1 = session.fetch('https://protected-site.com/page1')
    page2 = session.fetch('https://protected-site.com/page2')
```

## Element Selection

All fetchers return a `Selector` object with these methods:

### CSS Selectors

```python
page.css('h1::text').get()              # First h1 text
page.css('a::attr(href)').getall()      # All link hrefs
page.css('.quote .text::text').getall() # Nested selection
```

### XPath

```python
page.xpath('//div[@class="content"]/text()').getall()
page.xpath('//a/@href').getall()
```

### Find Methods

```python
page.find_all('div', class_='quote')       # By tag + attribute
page.find_by_text('Read more', tag='a')    # By text content
page.find_by_regex(r'\$\d+\.\d{2}')       # By regex pattern
```

### Similar Elements

Find elements with similar structure (useful for product listings, etc.):

```python
first_product = page.css('.product')[0]
all_similar = first_product.find_similar()
```

### Navigation

```python
el = page.css('.target')[0]
el.parent                # Parent element
el.children              # Child elements
el.next_sibling          # Next sibling
el.prev_sibling          # Previous sibling
```

## Python: Spider Framework

For multi-page crawling with link following. Ready-made templates skip the boilerplate: `CrawlSpider` (rule-based link following), `SitemapSpider` (sitemap/robots.txt), `XMLFeedSpider`/`CSVFeedSpider` (feeds), `ShopifySpider` (one item per variant). `AutoThrottle` tunes per-domain delay from response speed and backs off on `Retry-After`; `robots_txt_obey=True` respects Disallow/Crawl-delay; development mode caches responses to disk for replay while iterating on `parse()`.

```python
from scrapling.spiders import Spider, Request, Response

class QuotesSpider(Spider):
    name = "quotes"
    start_urls = ["https://quotes.toscrape.com/"]
    concurrent_requests = 10
    download_delay = 1

    async def parse(self, response: Response):
        for quote in response.css('.quote'):
            yield {
                "text": quote.css('.text::text').get(),
                "author": quote.css('.author::text').get(),
                "tags": quote.css('.tag::text').getall(),
            }

        next_page = response.css('.next a::attr(href)').get()
        if next_page:
            yield response.follow(next_page)

result = QuotesSpider().start()
print(f"Scraped {len(result.items)} quotes")
result.items.to_json("quotes.json")
```

### Multi-Session Spider

Route requests to different fetcher types:

```python
from scrapling.fetchers import FetcherSession, AsyncStealthySession

class SmartSpider(Spider):
    name = "smart"
    start_urls = ["https://example.com/"]

    def configure_sessions(self, manager):
        manager.add("fast", FetcherSession(impersonate="chrome"))
        manager.add("stealth", AsyncStealthySession(headless=True), lazy=True)

    async def parse(self, response: Response):
        for link in response.css('a::attr(href)').getall():
            if "protected" in link:
                yield Request(link, sid="stealth")
            else:
                yield Request(link, sid="fast", callback=self.parse)
```

### Pause/Resume Crawling

```python
spider = QuotesSpider(crawldir="./crawl_checkpoint")
spider.start()  # Ctrl+C to pause, re-run to resume from checkpoint
```

## Background API Capture

Find the JSON endpoints behind a rendered page without re-fetching: enable `record_requests=True` on a browser session, then search the saved responses:

```python
from scrapling.fetchers import StealthySession

with StealthySession(headless=True, record_requests=True) as session:
    session.fetch('https://example.com/app')
    for req in session.network.search(limit=None):
        print(req.url, req.status)
```

Completed requests only (4xx/5xx included, failed/unfinished omitted); only text content types (HTML/JSON/XML/JS) keep bodies. In Hermes, run this against the resident browser via `cdp_url`.

## Scrapy Integration (Bridge)

Use Scrapling's adaptive fetchers inside Scrapy pipelines:

```python
from scrapling.fetchers import Fetcher, StealthyFetcher

class ScraplingMiddleware:
    def process_request(self, request, spider):
        if "cloudflare" in request.url:
            # Use stealth fetcher for protected pages
            page = StealthyFetcher.fetch(request.url, headless=True, solve_cloudflare=True)
            return response_from_text(page.content, request.url, request)
        else:
            page = Fetcher.get(request.url)
            return response_from_text(page.content, request.url, request)
```

## Verification: 200 is not data

Three kinds of false positive; cheapest check first:

1. **Hard block** — 403/429, or a 200 whose body is a challenge page ("Just a moment", "Prove your humanity", "Access denied"). Fail it and grep the body for the challenge text rather than trusting the status.
2. **Soft block** — a real 200 with the site's own container classes, hundreds of KB, but only a handful of actual records; the rest are promo slots, placeholders, or rotating carousel stubs. Test by counting real records under a strict selector, requiring a business field on every record (price, link, date), and comparing against the site's own result count or pagination. Mismatch or empty fields means soft block.
3. **Partial success** — real records present but truncated (first N only, rate-limited). Check pagination and any "showing X of Y" marker.

Judge by structured data only: status code, byte size, and a non-empty selector are all satisfied by a soft block.

Switching clients is not switching channels. TLS impersonation defeats TLS/HTTP2 fingerprint checks only; IP reputation and session state are separate gates, so a new client often scores the same. Confirm IP-level throttling before escalating to a browser.

## Pitfalls

- **Soft-block false success** — 200 + large body + familiar container class names is not data. For list/search pages count real records and require price/link/date on each; never decide from `len(html)`.
- **Fingerprint spoofing ≠ anti-bot bypass** — `impersonate='chrome'` only solves TLS/HTTP2 fingerprinting; IP reputation and cookie state still apply. A new client often yields the same result, so treat it as one rung, not a universal fallback.
- **Browser install required**: run `scrapling install` after pip install -- without it, `DynamicFetcher` and `StealthyFetcher` will fail
- **Timeouts**: DynamicFetcher/StealthyFetcher timeout is in **milliseconds** (default 30000), Fetcher timeout is in **seconds**
- **Cloudflare bypass**: `solve_cloudflare=True` adds 5-15 seconds to fetch time -- only enable when needed
- **Resource usage**: StealthyFetcher runs a real browser -- limit concurrent usage
- **Legal**: always check robots.txt and website ToS before scraping. This library is for educational and research purposes
- **Python version**: requires Python 3.10+
- **Local MCP setup (verified 2026-12-09, working)**: root cause of the startup crash (`No module named 'mcp.server.fastmcp'`) was Hermes session `PYTHONPATH` pointing at the Hermes venv — its mcp 2.x shadowed this venv's mcp 1.x, and pip even skipped deps it thought were satisfied (`typing_extensions` missing). Working recipe: isolated venv `~/.scrapling-mcp-venv` (`pip install "scrapling[ai]" "mcp<2"` with `env -u PYTHONPATH`), launched via wrapper `~/.hermes/scripts/run-scrapling-mcp.sh` that unsets PYTHONPATH, registered with `hermes mcp add scrapling -- <wrapper>` (10 tools in 0.4.12). Never downgrade Hermes' own MCP env to suit Scrapling
- **MCP HTTP transport**: `--http` without `--auth-token`/`SCRAPLING_MCP_AUTH_TOKEN` refuses to start by design; `--no-auth` + `--host 0.0.0.0` exposes every tool to the network — keep stdio for local Hermes use
- **Hermes browser gate**: browser-backed fetchers attach via `cdp_url` to a resident browser and close their tabs after use; the browser-free `Fetcher` rung needs no gate and is the default escalation
- **Session leaks**: MCP/browser sessions hold real browser processes — close with `close_session` / context manager exit, every time
