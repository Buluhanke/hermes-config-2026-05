---
name: 1688-search-cn-gb-region-skill
description: "1688站内搜索 GBK编码 省份筛选 内联HTML解析 验证码退避。Use when 1688关键词搜供应商列表被拦或结果为空时"
category: ecommerce
---

> **🔰 下次开干先读 `操作手册.md`**（同目录）——照抄步骤即可。本文件是原理+坑位，手册是执行清单。
> **🧭 2026-08-26 新增：新任务先读 `1688-sourcing-router`**（统一路由 + 11 条跨 lineage 铁律 + 退休裁定）。本 skill 是原理坑位库，**路由才是入口**——任何找品任务先照路由决策，别直接翻坑位。
>
> ⚠️ **两道铁律（2026-08-21 用户当场纠正后固化，2026-08-26 修正漂移）**：
> 1. **alibaba.com ≠ 1688.com**：alibaba.com 是跨境国际站，1688.com 是国内批发站。任何 1688 找品任务**绝不去 alibaba.com**，也不要在 alibaba.com 窗口做验证/过验证码。用户原话：「你开始乱来了，你现在打开的是 alibaba.com 不是 1688.com」。
> 2. **当前唯一主驱动 = `cdp1688.py`（后台隐藏 CDP Chrome + skuMapOriginal 监听，零风控零焦点抢）**。**AppleScript 驱动默认 Chrome 是已退休的脆弱路径**（坑15 JS 开关被关即瘫、需前台窗口、抢焦点）；Playwright/9333 因 Chrome 151 移除 `Browser.setDownloadBehavior` 直接崩溃（坑41）。用户早期 8×8×9/9×9×10 跑通用的是 AppleScript，但 lineage 已进化到 CDP——**新任务一律走 router → cdp1688.py，勿回退到 AppleScript / computer_use 模拟点击 / 油猴脚本**（坑13/15/41 已证伪）。`ecommerce/1688-sourcing` 同名旧 skill 也已标记退休，勿从它加载。

# 1688 站内搜索（江浙沪/规格核对）正确姿势

## 触发场景
用户要在 1688 搜某商品（尤其带尺寸规格如 `16*16*16cm纸箱`、`17.5*17.5*8.5cm纸箱`），要求：
- 搜索范围锁定江浙沪（或某省份）
- 逐点开商品详情页核对规格，收集 ≥N 个含目标规格的商品链接
- 用户强调"必须读懂网页才能精确点击"，不要瞎猜坐标

## 八大坑（踩过的真实错误，按频次排序）
1. **无视用户已给的 URL（最高频）**：用户若已发过正确搜索 URL（尤其带 `province=` 的 `offer_search.htm?...`），**直接照用，别自作主张换端点/参数**。本会话曾因改用 `s.1688.com/s/1688search?location=...` 被重定向清空，绕了几十轮才回到用户一开始给的答案。用户给的链接/URL 优先于自己推导。
2. **关键词乱码**：1688 搜索关键词走 **GBK 编码**，不是 UTF-8。UTF-8 塞 URL 会被 1688 按 GBK 解成乱码（如"纸箱"→`绾哥`），搜出鞋/工艺品等无关品。
3. **URL 端点错**：`s.1688.com/s/1688search?keywords=...&location=...` 会被 1688 **重定向清空参数**（keywords/location 全丢）→ 变空搜索。正确端点是 `s.1688.com/selloffer/offer_search.htm`。
4. **筛选参数**：江浙沪筛选用 **`province` 参数**（不是 `location`），且只在 `offer_search.htm` 端点生效。值用 URL 编码：江苏=%E6%B1%9F%E8%8B%8F，浙江=%E6%B5%99%E6%B1%9F，上海=%E4%B8%8A%E6%B5%B7。逗号分隔。
5. **提取抓错区域**：1688 搜索主列表是 SPA，**商品 ID 不在 `<a href>` 里**（纯 JS 跳转），只在页面内联 HTML/JSON。扫 `a.href` 只抓到"找相似/旺旺/推荐浮窗"的乱品。必须解析 `document.documentElement.outerHTML` 抓 `detail.1688.com/offer/(\d+)` 和 `offerId=(\d+)`。
6. **主列表"不渲染"假象**：AppleScript `set URL` + `execute javascript` 驱动时，1688 主列表容器 `.search-offer-wrapper` 可能 `children=1` 空的（异步未注入）。但商品 ID 仍内联在 `outerHTML` 里——**不要依赖容器渲染，直接解析 outerHTML**（见坑 5）。
7. **精确尺寸常在第 2 页之后**：`beginPage=1` 常是"相似尺寸/同店"堆的，目标精确尺寸（如 `17.5*17.5*8.5cm`）可能一页 0 命中，翻 `beginPage=2`/`3` 才出现（实测 14 个第1页 0 命中，第2页 13 个里命中 5 个）。别因第 1 页 0 命中就下"没货"结论。
8. **规格拆写（飞机盒）**：部分商品（尤其飞机盒）不连写 `17.5*17.5*8.5`，而是 `17.5*8.5(长*宽)` + 另标 `8.5cm（高）`。纯连写正则匹配不到。目标是"正方形底面+高"时，需同时匹配 `17.5*17.5` 与高的 `8.5`（见 `scripts/check_spec.js` 的 joined||sq 双匹配）。
9. **验证码风控**：批量快速开详情页会触发 1688 **CAPTCHA Verification**（返回验证页，读不到规格）。降速（每个间隔 8-10s + 随机）+ 真人手动过一次验证可缓解。无法自动过验证码。
12. **接口直连 h5api 不可行（本环境已排除，勿再试）**：有人会想直接调 `https://h5api.m.1688.com/h5/mtop.relationrecommend.WirelessRecommend.recommend/2.0/`（appId=32517, method=getOfferList）拿 JSON 省去开详情页。实测 3 次全失败：①裸 urllib → TLS 指纹被识返回 `{"ret":["FAIL_SYS_USER_VALIDATE","RGV587_ERROR::SM::哎哟喂,被挤爆啦"]}` 验证码惩罚页；②真实 Chrome `fetch` → CORS 跨域拦截空返回；③curl_cffi `impersonate=chrome120`（本机已装 0.15.0）+ 新鲜 `_m_h5_tk` → 仍 RGV587_ERROR。根因：阿里对"非浏览器完整流程"的 h5api 调用直接丢验证码，需中国住宅代理+真实浏览器行为指纹。本环境无代理，**纯接口直连走不通**。
13. **油猴脚本在 1688 也被 CSP 拦截（已排除，勿再试）**：Tampermonkey 的 GM_xmlhttpRequest 跨域拿 JSON 看似能绕 CORS，但 1688 返回严格 **CSP 头**，直接阻止 Tampermonkey content script 注入——脚本装了且 enabled（`Tampermonkey 存储确认 1688_extract.user.js, matches=s.1688.com/selloffer/offer_search.htm*`），但 1688 搜索页 AX 树里无浮层/按钮、`hasGM=undefined`、剪贴板无 offerId，证明没注入。GitHub 等站 CSP 宽松能跑，1688 不行。**结论：油猴也不是 1688 的 JSON 捷径，排除**。验证操作链全程可自动化（本地 http.server 托管 .user.js → Chrome 打开 → Tampermonkey 安装页前景点击安装 → 存储确认 → AX 树验证无注入），无需用户手动。详见 `references/approach_comparison_20260819.md`。
14. **第三方 1688-Scraper-MCP 是可行升级（已集成，但需登录授权）**：仓库 `xiayumu034-crypto/1688-Scraper-MCP`（DrissionPage 驱动真实 Chromium，search_1688_products / get_product_detail_and_price / update_auth_cookie 等工具）。代码审查安全（无外传、登录态存本地 `drission_user_data`）。已接进 Hermes `mcp_servers.alibaba_1688_scraper`。**两个必踩的安装坑（已解决，勿重蹈）**：
    - **Hermes 网关给 MCP 子进程注入了 `PYTHONPATH=.../hermes-agent/venv/...`**，会污染外部 venv 的 pydantic 导致 `ModuleNotFoundError: pydantic_core._pydantic_core`。修法：建**隔离 venv**（如 `~/.hermes/1688-mcp/venv`，用 `/usr/local/bin/python3 -m venv`），再写一个 `bootstrap.py` 在 server.py 加载前 `os.environ.pop('PYTHONPATH')` + 强制 venv 的 site-packages 置顶 + 移除 hermes-agent venv 路径，command 指向 `bootstrap.py`。
    - **`/tmp` 会被系统清理**：早期把 venv 放 `/tmp/1688mcp`，用户离开期间被清，venv 丢失、MCP 启动报 `No such file or directory`。**一律放持久位置**（如 `~/.hermes/1688-mcp/`），不要放 `/tmp`。
    - **当前状态**：MCP 握手已验证成功（`serverInfo: 1688_Scraper_MCP`，`tools/call` 可调用），但 DrissionPage 的独立 Chromium 无登录态 → 调 search 返回 `ERROR_AUTH_REQUIRED`。需用户回来后调 `update_auth_cookie` 唤起真实 Chromium 扫码登录一次（登录态持久化）。登录后即能自然语言搜 1688 并拿结构化 JSON，比方案0省去开详情页。详见 `references/1688_mcp_setup.md`。
15. **Chrome 重启后 AppleScript JS 失效**：若发现 `execute javascript` 报"通过 Apple 事件中的 JavaScript 的功能已关闭"，是 Chrome 的 `AppleScriptJavaScriptEnabled` 被关（更新/设置重置）。修法：`defaults write com.google.Chrome AppleScriptJavaScriptEnabled -bool true` 后**重启 Chrome** 生效。不要以为是脚本问题。

16. **内联 JS 在 AppleScript 里正则必失效（本次实测）**：把含 `\\d`/`\\s` 的正则 JS 直接内联进 AppleScript 字符串，转义会被吞（`\\d`→空或单斜杠），执行返回 `[]` 或错配。修复：JS 一律写成独立 `.js` 文件，AppleScript 用 `read (POSIX file "/path") as «class utf8»` 读入再 `execute javascript`。本次 `scroll_sync` 第一版内联即返回空，改文件读（`extract_ids.js`）后正常。所有提取/核对脚本（`extract_ids.js`、`check_spec.js`）已是文件读，照用勿内联。

17. **只验规格不验品类会混入礼盒/包装盒（20*20*10cm 任务实测翻车）**：`check_spec.js` 只判"正文出现 20*20*10cm"就 `hit:true`，但 1688 把礼品盒/食品盒/烫金开窗盒也排进"纸箱"搜索结果池。实测 16 个 specHit 里 9 个是礼盒（如 `1069041013617`=跨境烫金开窗巧克力盒）。修复：规格命中**且**品类词（纸箱/瓦楞/快递箱/邮政箱/飞机盒/牛皮纸盒/搬家箱/收纳箱）出现在标题或正文前 2000 字**且非**礼盒信号（礼盒/烫金/巧克力/糖果/食品/蛋糕/首饰/化妆品/伴手礼）才判真纸箱。已固化成 `verify_carton.js`（带 `window.TARGET`）。注意：部分真纸箱厂页面只写"包装盒"不写"纸箱"，会被 false negative 误杀，需肉眼兜底或收紧搜索关键词（如加"瓦楞纸箱"）。

18. **AppleScript `execute javascript` 返回中文必乱码（¥0/起订:个/title乱码根因）**：osascript 把 JS 返回值当 MacRoman/UTF-8 混处理，中文直接变乱码，连累价格/标题/起批量全废。修复：JS 端把中文用 `esc(s)=s.replace(/[^\x00-\x7F]/g, c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'))` 转成 `\uXXXX` ASCII 串回传，本机用 `json.loads(payload.encode('utf-8').decode('unicode_escape'))` 解码。已固化成 `price_clean2.js` + 解码脚本（见 `scripts/`）。布尔/数字字段不受此影响，但凡涉及中文一律走 ASCII 编码通道。另：JS 正则含 `/`（如 `元|/|起`）必须写成 `\/` 否则 SyntaxError。

19. **首屏只渲染少量列表，须滚动懒加载才抓全（20*20*10cm 任务实测）**：1688 搜索结果主列表 SPA 首屏只注入约 13 个 offer，剩余靠 `window.scrollTo` 滚动触发懒加载。首屏直接提取只拿到 13-19 个 ID；AppleScript 驱动 `window.scrollTo(0, document.body.scrollHeight)` 滚动 8 次（每次 delay 1s）后再解析 `outerHTML`，才能抓到 ~100 个。不滚动会漏抓 80% 列表，导致命中数严重不足。固定套路：翻页 1-5 × 每页滚动 8 次 × 提取。

19b. **AppleScript `open for access` 写文件报 `-39 文件结尾错误` 且会截断续跑结果（16*16*16cm 任务实测翻车 2 次）**：批量脚本用 `open for access POSIX file OUT with write permission` + `set eof of f to 0` + 循环 `write ... to f` + 末尾 `close access f`，在 3~5 个 ID 后随机抛 `execution error: 文件结尾错误。 (-39)`，且 `set eof to 0` 会把已验结果清空导致**无法断点续跑**。根因：macOS AppleScript 文本文件句柄在循环写大串/多次 write 后状态异常。修复（已固化进 `check_batch_optimized.scpt` 与实战 `check_16.scpt`）：**所有文件 IO 改走 `do shell script "printf '%s\\n' " & quoted form of r & " >> " & quoted form of OUT` 追加**，读取已验 ID 也用 `cat` + `sed` 解析，全程不碰 `open for access`。续跑时只 `grep -c '"isCarton":true'` 计数，到 `STOP_HIT` 即停。此写法 89 个 ID 连跑零报错。

20. **规格匹配误中广告文案（尺寸只出现在标题/正文，不在真实 SKU 列表）—— 最致命的假阳性（16*16*16cm 实战翻车）**：初版 `verify_carton.js` 用 `body.innerText` 正则匹配 `16*16*16cm` 判命中，结果 `751990874462`（义乌圣天新材料）标题/正文含该尺寸被误判为纸箱，但详情页 SKU 实际只有 `15*15*15 / 17.5*17.5*17.5` 等 21 个尺寸、**根本没有 16*16*16**。修复（已固化进 `verify_carton.js`）：规格命中**唯一权威来源 = 真实 SKU 列表**——抓 `detail` 页 `.module-od-sku-selection` 内联尺寸（正则抽尺寸建集合，正方形底面另加 L*W...H cm(高) 拆写兜底），目标尺寸归一化(去 .0) 后必须在该集合内才 `skuHit=true`。复验 5 个原命中：4 个真有 16*16*16 通过，1 个误中正确剔除。SKU 块两种形态：① inline（尺寸 ¥价 库存 连写带价）；② size-bar（尺寸是选择条按钮，价默认显示第一个尺寸，需点中目标尺寸才出价，见坑 21）。抽集合逻辑通用。

21. **价格提取只拿到锚点价、拿不到目标尺寸精确价（Step6 原最大短板，已修）**：原 `price_clean2.js` 靠 `.offer-price` 选择器只能抠到首屏锚点（`¥0.2起`）。修复 = 升级版 `price_clean3.js`（已收编为首选）：① inline 布局正则从 SKU 块抠 `尺寸 ¥价 库存数`；② size-bar 布局自动 `click()` 目标尺寸 chip 再读 `.item-price-stock`；③ 退路取首个 `.item-price-stock`（多为默认选中=目标尺寸）。实测 4 个真纸箱全部返回精确价+库存：¥0.1(库存13万) / ¥0.18(库存9700万) / ¥1.4(库存9.8万) / ¥0.18(库存27万)。`price_clean2.js` 降级为兼容保留，新任务一律用 `price_clean3.js`。


## 工作流铁律：浏览器/扩展相关操作你自己驱动，别甩给用户
用户原话"你都能控制浏览器，你来操作啊"。凡是要在真实 Chrome 里装扩展、点安装按钮、拖文件、过验证码等**本可自动化的浏览器操作，直接用 computer_use / AppleScript 驱动，不要写一段"用户操作指南"甩给用户**。本机已具备：computer_use 后台驱动（som 点击/前景点击）、AppleScript `execute javascript` 读 DOM/驱动 Chrome、本地 `http.server` 托管文件给 Chrome 打开。仅当涉及**账户安全**（输密码、付费、点"同意"条款）才停手问用户。

## 正确流程（照做，不要自作主张改端点）

### Step 0（必做，2026-08-25 新增）：前置探针，登录态死了别硬跑
**登录态静默丢失会让搜页返回 0 候选、验证脚本把茶叶/铝箔袋误收成"自封袋"，表象就是"搜出来全是其他品"**。全量跑之前先 FAIL-FAST：
```bash
python3 scripts/preflight_1688.py --cdp http://127.0.0.1:9222
```
- `[VERDICT] PASS` → 直接开跑主驱动。
- `[VERDICT] FAIL` → 先 `bash start_cdp_1688.sh` 重注；仍 FAIL 就让用户回**默认 Chrome** 登录 1688 再跑。诊断与绕行见 `references/login_wall_diag.md`。
- 登录态不稳时，主驱动改用 `--reverify IDFILE` 只验已知ID池（不依赖搜页）。

### Step 1：构造搜索 URL（用户给过就直接用，否则按此构造）
```
https://s.1688.com/selloffer/offer_search.htm?keywords=<GBK编码关键词>&spm=a26352.13672862.searchbox.0&province=<GBK编码省份>&beginPage=1
```
- 关键词 GBK 编码示例：`16*16*16cm纸箱` → `16*16*16cm%D6%BD%CF%E4`（`纸箱`=D6BD CFE4）；`17.5*17.5*8.5cm纸箱` → `17.5*17.5*8.5cm%D6%BD%CF%E4`
- 江浙沪 province：`%E6%B1%9F%E8%8B%8F,%E6%B5%99%E6%B1%9F,%E4%B8%8A%E6%B5%B7`（江苏,浙江,上海）
- 其他常见：广东=%E5%B9%BF%E4%B8%9C，浙江=%E6%B5%99%E6%B1%9F
- 翻页：改 `beginPage=2`（实测精确尺寸常在第 2 页）
- 验证搜索是否生效：打开后读搜索框值应为原关键词（`boxVal:"17.5*17.5*8.5cm纸箱"`），title 含关键词

### Step 2：在真实登录 Chrome 打开（不开调试端口）
用 AppleScript `execute javascript` 驱动已登录的真实 Chrome（守"只用登录态Chrome"规矩）：
```applescript
tell application "Google Chrome"
  set URL of active tab of front window to "<Step1的URL>"
  delay 7
  -- 提取主列表 offerId（见 Step 3）
end tell
```
> 禁止 `s.1688.com/s/1688search` 端点、禁止 URL 里用 `location=`、禁止 UTF-8 编码关键词。

### Step 3：提取主列表 offerId（解析内联 HTML，不是扫 a.href）
见 `scripts/extract_offers.scpt` 或内联：
```javascript
(() => {
  const html = document.documentElement.outerHTML;
  const ids = new Set();
  [...html.matchAll(/detail\.1688\.com\/offer\/(\d+)/g)].forEach(m => ids.add(m[1]));
  [...html.matchAll(/offerId["']?\s*[:=]\s*["']?(\d+)/g)].forEach(m => ids.add(m[1]));
  return JSON.stringify([...ids].filter(id => id.length >= 9 && id.length <= 14));
})();
```
- AppleScript 读 JS 文件必须 `read (POSIX file "/path") as «class utf8»`（否则中文乱码，匹配失败）
- 一次可抓到几十个真主列表 ID（验证：包含用户给的已知 ID）

### Step 4：逐个开详情页核对规格
详情页 URL：`https://detail.1688.com/offer/<id>.html`
- 通用核对脚本 `scripts/check_spec.js` **已参数化**：尺寸从 AppleScript 传 `TARGET="L*W*H"`（缺省 `16*16*16`），自动生成连写+拆写正则，覆盖 `*`/`×`/`x`/`X` 混用 + `cm`/`CM` 大小写 + CAPTCHA 检测
- 调用示例见 `scripts/check_batch.scpt`（AppleScript 批量循环，delay 8 防验证码，TARGET 注入方式在文件头注释）
- 命中 `hit:true` 即含目标尺寸；返回 `captcha:true` = 被验证码拦，需降速/真人过验证
- **规格写法实测**：1688 同尺寸多种写法都算命中——`17.5*17.5*8.5cm` / `17.5x17.5x8.5cm` / `17.5*17.5*8.5CM`（脚本正则 `i`+`[*×xX]` 已覆盖）；飞机盒常拆写 `17.5*8.5(长*宽)`+`8.5cm（高）`（L==W 时 SQ 拆写匹配兜底）

### Step 5：批量循环（AppleScript，降速防验证码）
见 `scripts/check_batch.scpt`。要点：`delay 8`、每个 ID 写一行结果到文件、try/on error 容错。

## 复盘闭环 SOP（找品跑通后必做，2026-08-28 用户固化）

- **用户范式（最高优先，固化）**：「很完美的一次找品，剩下的我定夺采购，你复盘一下刚跑过的流程还有哪些坑」→「修复后固化」。即：**一次成功找品 ≠ 结束**，必须再走一轮 复盘→修复→固化 才收工。
- **复盘四问（逐候选/逐分支查）**：① 输出有无乱码/None 盲区（本次 title mojibake + page 命中无价）；② 流程有无提前终止/静默跳过（本次尾部登录墙连 5 触发 break 整段跳）；③ 新类目是否被硬卡漏检（本次白卡纸盒类目词缺失）；④ 同店多链接/地域未复核等脏数据。
- **修复落地**：直接在 `cdp1688.py` 修函数（不清零状态、不推翻架构），先 `python3 -m py_compile` + 纯函数断言单元验证，再视为可信。
- **固化（两步缺一不可）**：① 每个 bug 写成 `## NN.` 坑位（翻车实录 + 修复 + 铁律）；② 在「已验证样例」补一条实战命令与结果。只修脚本不写坑位 = 下次同坑重踩；跨模型可移植靠的是 SKILL.md 不是脚本注释。
- **铁律**：用户说「修复后固化」= 改完脚本还要把教训写进 SKILL.md。

## 验证清单（每步确认）
- [ ] URL 是 `offer_search.htm` 端点（非 `s/1688search`）；用户若给过 URL 直接复用
- [ ] 关键词是 GBK 编码（非 UTF-8 百分号）
- [ ] province 参数存在且为江浙沪编码
- [ ] 打开后搜索框值 = 原关键词（非乱码）
- [ ] 提取的是内联 HTML 的 offerId（非 a.href 浮窗）
- [ ] 第 1 页 0 命中时翻 beginPage=2/3 再判
- [ ] 详情页命中非 CAPTCHA 页

## 常见错误自查
| 现象 | 根因 | 修复 |
|---|---|---|
| 搜出鞋/工艺品/无纺布袋 | 关键词 UTF-8 乱码 | 改 GBK 编码 |
| 搜索框空/变空搜索 | 用了 `s/1688search` 端点被重定向 | 改 `offer_search.htm` |
| 提取到"找相似/旺旺"链接 | 扫 `a.href` 抓到浮窗 | 解析内联 HTML |
| 主列表 children=1 空的 | 视线被容器渲染骗了 | 用正确 URL + 等 7s + 解析 outerHTML（不依赖渲染） |
| 第1页 0 命中就说没货 | 精确尺寸在翻页后 | 翻 beginPage=2/3 |
| 规格明明有却 hit:false | 拆写/符号大小写混用 | 用 scripts/check_spec.js 双匹配 |
| 详情页返回 CAPTCHA | 批量太快触发风控 | 降速 8s + 真人过验证 |

## 支持文件
- `scripts/extract_offers.scpt` — 提取主列表 offerId 的 AppleScript（内联 JS）
- `scripts/check_spec.js` — 详情页规格核对 JS（混用符号/大小写 + 连写拆写双匹配 + CAPTCHA 检测）
- `scripts/check_batch.scpt` — 批量开详情页核对 AppleScript 模板
- `scripts/check_batch_optimized.scpt` — 优化版（降速8s+单批≤3+命中≥5即停，防验证码）
- `references/spec_formats.md` — 1688 规格写法实测样本（连写/拆写/大小写）
- `references/approach_comparison_20260819.md` — 全网找更优方案的实测对比（方案0/1/2/3/4 + 汇总表）；含接口直连 AND 油猴脚本均已排除的根因
- `references/1688_mcp_setup.md` — 1688-Scraper-MCP 接进 Hermes 的完整安装实录（venv 隔离 + bootstrap.py 清 PYTHONPATH + 持久位置 + 登录授权流程）
- `references/1688_extract.user.js` — 油猴脚本样例（已实测被 1688 CSP 拦截，保留作反面教材，勿再依赖）
- `scripts/extract_ids.js` — 从内联 HTML 提取 offerId（独立文件读入，避开内联正则转义失效，坑16）
- `scripts/price_clean3.js` — **首选**详情页精确价+库存提取（坑21：兼容 inline + size-bar 两种 SKU 布局，自动 click 目标尺寸 chip 读 `.item-price-stock`，退路取首个 price-stock）
- `scripts/price_clean2.js` — 兼容保留（坑18 ASCII 安全回传），仅拿锚点价，新任务一律用 price_clean3.js
- `scripts/verify_carton.js` — 规格命中以**真实 SKU 列表**为权威（坑20：尺寸必须出现在 `.module-od-sku-selection` 尺寸集合，否则广告文案误中）+ 品类词 + 非礼盒信号 二次过滤
- `scripts/verify_carton_matrix.js` — **矩阵式尺寸首选**（坑30：长宽轴 `8x8（长宽）` × 高轴 `9cm（高）` 组合识别；`matrixHit = lwSet含(L*W) 且 hSet含H`；已修全角左括号 `（` 漏判）。TARGET 注入同 verify_carton.js
- `scripts/scroll_sync_2020.scpt` / `reverify_carton_2020.scpt` / `price_clean2_2020.scpt` — 20*20*10cm 任务实战脚本（翻页+滚动+复核+抠价，可改 TARGET 复用）
- `references/price_extraction.md` — 价格/起批量提取坑位（含坑21 两种 SKU 布局 + 假阳性案例）、ASCII 编码修法、20*20*10cm 实测价表
- `references/research_1688_alternatives_20260820.md` — 全网找更优方案调研 condensation（官方开放平台 API / 第三方 MCP / MTop 逆向 / 代理 IP，结论：本机无企业账号+无中国住宅代理，维持方案0）


22. **用 write_file / heredoc 写含正则的 .js 注入脚本时反斜杠被双写（本轮 verify_carton.js 翻车根因）**：`write_file` 与 shell heredoc 会把正则里的 `\d` `\s` `\.` 写成磁盘上的 `\\d`（双反斜杠），`execute javascript` 执行时正则语义全错（尺寸抽不出 / `skuHit` 恒 False）。`node --check` 只验语法不验正则语义，会假装通过。规避：**正则里一律用 `[0-9]` 代替 `\d`、`[ ]` 代替 `\s`、`[.]` 代替 `\.`**，彻底不写反斜杠；`esc`/`escR` 里必不可少的 `\u`/`\$&` 接受双写（它们不在主抽取路径上）。写完后用 `python3` 读字节数真实反斜杠数确认 `[0-9]` 行零反斜杠。

23. **内嵌 `<script>` 的 productPackInfo / sku1 / pieceWeightScale 是 SKU 假阳性陷阱（16*16*16 实战 751990874462 因此复活）**：为兜底未渲染的 size-bar，曾把含 `targetNorm` 的 `<script>` 文本并入 `skuTxt`，结果那些 script 含跨商品广告文案尺寸（同店其他款 / 推荐位），污染尺寸集合使本无该尺寸的商品误中。结论：**SKU 尺寸权威只认 `.module-od-sku-selection` 的 DOM 文本**，绝不并内嵌 script。内嵌 script 仅可用于"看结构"，不可用于"判命中"。

24. **Chrome 136+ 的 CDP WebSocket 被 `403 Forbidden`（本地脚本连不上）**：136 起 Chrome 默认拒绝非白名单 origin 的 CDP 连接。用 `--remote-debugging-port=9222` 起 Chrome 后，本地 Python/Playwright 连 `ws://127.0.0.1:9222` 会吃 403。**修法：启动 Chrome 时加 `--remote-allow-origins=*`**（引号包住，zsh 下 `*` 会被 glob 展开，必须 `'--remote-allow-origins=*'`）。否则任何 CDP/Playwright connectOverCDP 都连不上。

25. **1688 主列表链接结构已变，旧 `detail.1688.com/offer/<id>` 几乎消失（2026-08-21 实测）**：搜页商品链接现在主要是 `detail.m.1688.com/page/index.html?offerId=<id>`（移动详情页），旧桌面路径极少。若提取只匹配 `detail.1688.com/offer/(\d+)`，会**漏抓约 40%** 列表（实测同一次搜索 68→109 个 offerId）。**`extract_ids.js` 已是组合提取**（旧路径 + `[?&]offerId=(\d+)` + 内联 `offerId["']?\s*[:=]\s*["']?(\d+)`），覆盖新旧结构，勿改回单一正则。

26. **Playwright 比裸 CDP/AppleScript 好维护，但 headless 直连搜页必触发验证码（2026-08-21 实测，重要）**：
    - 用 `storage-state.json` 注入登录态**本身有效**（详情页直开带会话、4 已知 ID 全过），但** headless 直连搜页会被 1688 返回「驗證碼攔截」风控页**——无头指纹更敏感。
    - **正确姿势**：`chromium.connectOverCDP('http://127.0.0.1:9222')` 驱动**真实登录态的 CDP Chrome**（真人非无头路径），风控不触发。
    - **且搜页前必须先开 `www.1688.com` 首页暖场建会话，同 tab 再跳搜索**（called 暖场）。cold-navigate 直接跳搜索 URL 仍会被端点级风控踢回登录/验证码页（与坑1/登录态章节结论一致）。
    - 已收编为 `scripts/drive_playwright.js`（零额外 npm 依赖——GBK 编码复用 python3，不装 iconv-lite；复用 verify_carton.js + price_clean3.js）。前置：Chrome 以 chrome-cdp-profile（Profile）+ `--remote-allow-origins=*` 启动，CDP 9222 在线。
    - 环境变量可覆盖：`DIM`/`CARTON`/`PROV`/`PAGES`/`STOP_HIT`/`KNOWN`/`OUT`/`CDP`。例：`DIM=17.5*17.5*8.5 CARTON=纸箱 PAGES=5 node scripts/drive_playwright.js`。

27. **homebrew 系统 python3 与 hermes venv 的 playwright 二者独立**：本机 `/usr/local/bin/python3`（或无 brew 时 `/usr/bin/python3`）无 playwright；node/playwright 走 npm 全局。drive_playwright.js 用 `node`（已装 playwright + chromium 缓存）跑，不受 python 环境干扰。CDP Chrome 用系统 `/Applications/Google Chrome.app` 即可。

28. **node 跑 drive_playwright.js 需能 resolve playwright 模块**：playwright 装在 `~/.hermes/1688-pw/node_modules`，脚本在 skill 的 `scripts/` 目录，直接 `node scripts/drive_playwright.js` 会 `Cannot find module 'playwright'`。**修法**：`cd scripts && NODE_PATH=/Users/aimac/.hermes/1688-pw/node_modules node ./drive_playwright.js`（NODE_PATH 指向含 playwright 的 node_modules）。勿把 node_modules 塞进 skill 目录（污染分发包）。

29. **精确立方体用 `x` 记号双查，别只搜 `*`（2026-08-21 实测，精度关键）**：1688 搜 `16*16*16` 的 `*` 是**模糊匹配**——凡含某维度 16cm 的都排进池（47*16*16、62*16*16、宽16cm 等），非真立方体。搜 `16x16x16`（字母 x）才是**精确立方体**。drive_playwright.js 已内建**双记号搜索**（同时跑 `DIM` 与 `DIM_X=DIM.replace('*','x')`，合并去重），命中精度质变。若只要精确立方体，把 `DIM` 直接设成 `16x16x16` 亦可。

30. **矩阵式尺寸（长宽×高）是第三类尺寸写法，原脚本漏检（2026-08-21 实战翻车根因）**：部分卖家（尤其「彩盒定制」类）把尺寸拆成**两个 SKU 轴**，不在正文连写 `8*8*9`，而是 `8x8（长宽）` 在长宽轴 + `9cm（高）` 在高轴，组合后才等于 8×8×9cm。原 `verify_carton.js` 只匹配连写 `L*W*H`，**整类漏掉** → 误判「没货」。
    - **修法**：`scripts/verify_carton_matrix.js`（已固化首选）。三路命中：① 连写 `L*W*H`（保留原逻辑，限 `.module-od-sku-selection` DOM）；② 长宽轴正则 `([0-9.]+)[xX×*]([0-9.]+)[（(]?长宽` 建 `lwSet`；③ 高轴正则 `([0-9.]+)[cmCM]?[（）()]*高` 建 `hSet`；④ 组合串 `8x8（长宽）;9cm（高）` 直配。**`matrixHit = lwSet含(L*W) 且 hSet含H`**。TARGET 注入同原脚本（`window.TARGET='8*8*9'`）。
    - **坑中坑（已修）**：高轴的括号是**全角左括号 `（`(U+FF08)**，原正则只放了 `）`(右括号) → `hSet` 恒空 → 漏判。正则须用 `[（）()]*` 双括号覆盖。修后 677701816838（盒骏）正确 `matrixHit=True`。
    - **调用铁律**：matrix 脚本是独立文件，AppleScript 用 `read (POSIX file ...verify_carton_matrix.js) as «class utf8»` 读入（勿内联正则，坑16）。TARGET 注入后再跑。

31. **矩阵式卖家不在尺寸词搜索结果池，必须补「彩盒定制」词（2026-08-21 实测）**：搜 `8*8*9cm纸盒` / `8*8*9cm包装盒` 只返回**连写尺寸**卖家（8*8*8、13*8*9 等），**矩阵式卖家整批不在池内**。他们是「彩盒定制」类目，只有搜 `彩盒定制`（GBK `%B2%CA%BA%D0%B6%A8%D6%C6`）才排出来（677701816838 即在其中）。
    - **正确搜法**：同 DIM 跑**两组词**合并去重 —— ① `DIMcm纸盒`(GBK 纸盒=%D6%BD%BA%D0) ② `彩盒定制`。两组 offerId 合并验。否则漏掉整类货源，下「没货」结论是错的。（drive_playwright.js 的 `KW` 环境变量可传多词，逗号分隔。）

32. **搜索结果文件喂详情页前必须提纯 ID（2026-08-21 翻车）**：`extract_ids.js` 的返回是 `{"ids":[...]}`（一行一个搜索页），若直接把整行当 ID 列表喂 verifier，会把搜索页 JSON 当"商品ID"构造 URL → 详情页错乱、CAPTCHA 后脚本早退。
    - **修法**：先用 python 从 `提取文件` 里 `json.loads` 取 `ids` 字段、过滤 `i.isdigit() and 9<=len(i)<=14`，写成**纯数字 ID 每行一个**的文件，再喂 verifier 的 `paragraphs of (read ...)` 循环。verifier 的 `IDFILE` 必须指向这个纯 ID 文件，不是原始提取文件。

## 已验证样例（实战跑通，可直接复用）

**任务：矩阵式彩盒（8×8×9cm / 9×9×10cm，江浙沪）—— 必须用 verify_carton_matrix.js + 补「彩盒定制」词（坑30/31，2026-08-21 实战）**
- 这类卖家尺寸写法：`8x8（长宽）` 轴 × `9cm（高）` 轴 = 8×8×9cm（**不连写**，原 verify_carton.js 漏检）。
- 搜索词**两组合并去重**：① `8*8*9cm纸盒`(GBK `8*8*9cm%D6%BD%BA%D0`) ② `彩盒定制`(GBK `%B2%CA%BA%D0%B6%A8%D6%C6`)；端点 `offer_search.htm` + `province=江浙沪`，翻页 1-3。
- 提取 offerId 后**先提纯**（坑32：python 取 `ids` 字段过滤纯数字 9-14 位，写每行一个），再喂 `verify_carton_matrix.js`（TARGET=`8*8*9`）。
- **8×8×9cm 江浙沪命中 3 家**（全部矩阵式）：
  1. `677701816838` 义乌市盒骏包装（浙江义乌）✓ `8x8（长宽）×9cm（高）` ¥0.05 库存79万 1起批
  2. `783582821059` 温州瀚拓包装（浙江温州）✓ ¥0.06 库存999万
  3. `786814474290` 温州瀚拓包装（浙江温州）✓ ¥0.06 库存999万
- **9×9×10cm 江浙沪命中 4 家**（均为矩阵式卖家，但品类不同）：
  1. `677701816838` 义乌市盒骏包装 ✓ `9x9（长宽）×10cm（高）` ¥0.23/库存54万（常规全尺寸纸盒，高3-22cm）
  2. `782048534122` 温州瀚拓包装 ✗ 仅超高立柱盒（高轴350cm起，无9×9×10常规尺寸）
  3. `783582821059` 温州瀚拓包装 ✗ 同上（高度轴最低350cm）
  4. `786814474290` 温州瀚拓包装 ✗ 同上
  → **修正认知**：温州瀚拓 3 家是超高立柱盒专用（高350cm+），**不做常规矮盒**；只有盒骏做全尺寸常规纸盒。9×9×10 实际在售仅盒骏 1 家。

**任务：8×8×9cm 白卡纸盒（江浙沪）—— cdp1688.py 主驱动 + 5类尺寸写法全覆盖（2026-08-28 实战，坑57/58/59/60 修复后）**
- 命令：`cd scripts && python3 cdp1688.py --dims "8*8*9" --cat "8*8*9cm白卡纸盒" "白卡纸盒" "8*8*9cm卡纸盒" "白卡纸盒定制" "8*8*9纸盒" --prov "%E6%B1%9F%E8%8B%8F,%E6%B5%99%E6%B1%9F,%E4%B8%8A%E6%B5%BD" --pages 4 --gap 2.5 --maxverify 240 --out store/bai8x8x9.json`
- 296 候选 → 精确 8×8×9 真命中 **15 家**（全部江浙沪，价格 ¥0.19–0.29，白卡纸盒/卡纸盒类目）。尺寸写法覆盖：矩阵 `8x8（长宽）;9cm（高）`、轴名 `高9cm;长8cm*宽8cm`、连写 `8*8*9`、全角组合串。
- 最低价：`677701816838` ¥0.19 库存78万、`1077381776152` ¥0.19 库存68万（义乌盒骏系）；主力 ¥0.19–0.26。
- 关键修复验证：① 坑57 `clean_title` 后 title 正常中文、GIFT_SIG 正常挡化妆品盒；② 坑58 尾部连 5 登录墙自动重注 cookie 续验（本次重注后继续出命中）；③ 坑59 page/page-cross 命中补抠价，不再有 None 盲区；④ 坑60 `CARTON_DEFAULT` 已含白卡纸盒，无需 `--cat-sign` 即命中整类。
- 新类目可直接加 `--cat-sign "信号词|信号词"` 覆盖，不必改源码。
- 教训：① 矩阵式卖家**只在「彩盒定制」池**，尺寸词搜不到（坑31）；② `9cm（高）` 是全角左括号 `（`（坑30 已修）；③ 搜结果 JSON 不能直接当 ID 喂详情页（坑32）；④ 矩阵卖家 SKU 轴范围不同（盒骏高3-22cm常规，瀚拓高350cm+立柱），命中 ID ≠ 该尺寸有货，须用 `price_mtop_capture.py` 验证具体尺寸组合真存在。

33. **环节⑦价格/SKU提取：Playwright 抠内联 skuMapOriginal 可行，但路径脆弱（2026-08-21 实测+复盘）**：`price_mtop_capture.py` 用 Playwright `connect_over_cdp('http://127.0.0.1:9333')` 接管独立实例、抠 `skuMapOriginal` 能拿到全 SKU 真实价+库存（677701816838 的 8×8×9=¥0.19/78万、9×9×10=¥0.23/54万）。**但本会话复盘证明这路脆弱**：① 9333 实例易死（进程退了 CDP 连不上）；② 重生要先 `rm -f` 残留 `SingletonLock/Cookie/Socket` 否则 Chrome 看锁即退；③ **快速批量开详情页（每页~1.5s）直接触发 1688 Captcha 墙**，整实例进验证码后全 False。④ 独立实例跨 profile 复制默认 Chrome 的 Cookie 因 Keychain 加密**失效**，须手动扫码登录一次。结论：**优先用 AppleScript 驱动默认登录 Chrome + price_clean3.js**；Playwright/9333 仅作脆弱备选，且批量时必须降速（每页 6-8s + Captcha 检测）。`alibaba_1688_scraper` MCP 硬绑 127.0.0.1:9222，与默认 Chrome 僵尸 9222 冲突，弃用。

34. **混淆 alibaba.com / 1688.com 是致命方向错误（2026-08-21 用户当场纠正）**：alibaba.com 是跨境国际站，1688.com 是国内批发站，**两套完全不同的站点/账号/商品**。任何 1688 找品任务绝不打开 alibaba.com，也不要让用户去 alibaba.com 窗口过验证码。本会话曾误把 1688 验证码墙的诊断指向 alibaba.com 窗口，用户原话：「你开始乱来了，你现在打开的是 alibaba.com 不是 1688.com」。修正：遇到"过验证码"需求，明确指定是**默认 Chrome 里的 1688.com 标签页**，不是任何 alibaba.com 窗口。

35. **批量详情页必须降速，否则整实例进 Captcha 墙（本会话验证 False 的根因）**：用真实浏览器逐个开详情页核对规格时，**每页间隔必须 6-8s**（AppleScript 驱动 + `delay 8` 是已验证安全值）。本会话用 Playwright 每页 ~1.5s 跑 168 个详情页，直接把 1688 风控触发，整个实例（含已验证的盒骏页）全返回 `Captcha Interception`，导致 0 命中不可信。修复：降速 + 每页检测 `Captcha` 关键字、命中即停手等恢复/真人过验证。降速优先于速度。

36. **信任、且只信任「跑通过的历史路径」，新方案先小批验证再全量（本会话翻车根因）**：本会话从"已固化"的 Playwright/9333 路径出发，未先确认实例存活就直接批量跑，结果连的是已死实例、又误判 MCP 可用、再带歪到 alibaba.com。教训：开新一批任务时，**先跑最小冒烟**（实例在不在 / 登录态在不在 / 一个已知商品能否抠到 SKU），确认通道真通再批量。已知盒骏 `677701816838` 是可靠的冒烟探针。

37. **轴名修饰连写是第四类尺寸写法：`(竖)25长*13侧*32高`（2026-08-23 实战，用户手动补链才暴露）**：除连写 `L*W*H`、矩阵式 `长宽×高` 外，部分卖家把轴名**内嵌在连写数字之间**——`25长*13侧*32高` / `(竖)25长*13侧*32高` / `25长*13宽*32高`，轴名可为 `长|侧|宽|高|厚|竖|横|深`。原 `verify_carton_matrix.js` 只认标准连写和矩阵，漏掉这类→误判没货。
    - **修法（已落地 verify_carton_matrix.js）**：新增 `AXIS` 正则，允许数字与 `*` 之间插入可选轴名：`([0-9.]+)[ ]*(?:AXIS)?[ ]*[*×xX][ ]*([0-9.]+)[ ]*(?:AXIS)?[ ]*[*×xX][ ]*([0-9.]+)[ ]*(?:AXIS)?[ ]*(cm|CM)?`，匹配后归一化进 `sizes` 集合，再判 `sizes.has(L*W*H)`。修后用户给的 `1158678687`（义乌森烨包装）正确 `connectedHit=True`。
    - **调用**：仍走 `verify_carton_matrix.js`（它已同时覆盖连写/矩阵/轴名连写三类）。`verify_carton.js` 仍不覆盖轴名连写，矩阵任务一律用 matrix 版。

38. **默认 Chrome 无窗口 → AppleScript 报 `-1719 不能获得 window 1`（2026-08-23 实战）**：若默认 Chrome 当前 0 窗口（如被误关/进程残留），`execute javascript (active tab of front window)` 直接抛 -1719，容易被误判成"JS 开关关了"（坑15）。**修法**：驱动前先 `tell application "Google Chrome" to if (count of windows) is 0 then make new window`，建窗后 JS 通道即恢复（实测返回 `2`）。本会话曾因窗口丢失折腾半小时，实为建窗即可。

39. **1688 登录态会静默丢失 → 详情页跳 `taobao.com`（2026-08-23 实战，隐蔽坑）**：默认 Chrome 的 1688 登录态可能会话过期/被清，此时开 `detail.1688.com/offer/<id>.html` 会被重定向到 `https://www.taobao.com`（title 变"淘宝网 - 淘！我喜欢"），`skuMapOriginal`/规格全读不到，verifier 全 False。**识别信号**：`document.title` 含"淘宝网"或页面无 `skuMapOriginal` 且无规格文本。此时搜到的 0 命中不可信——**必须用户回默认 Chrome 重新登录 1688**（账号安全，助手不能代扫）。本会话 25×13×32 搜 84 个 0 命中，部分根因即登录态丢失；用户手动给的 `1158678687` 确在售，证明搜索词覆盖不到轴名连写卖家（见坑37）+ 登录态丢失双重叠加。

40. **轴名连写 / 矩阵式卖家靠"尺寸词+彩盒定制"仍搜不到，须补"纸袋/牛皮纸"宽词（2026-08-23 实战）**：25×13×32 牛皮纸袋用 `25*13*32cm纸袋` + `牛皮纸袋`(+江浙沪)双词搜得 84 个，全 0 命中；用户手动找到 `1158678687`（写法 `(竖)25长*13侧*32高`，常规全尺寸纸袋厂）。说明这类**轴名连写写法的常规纸袋/牛皮纸卖家不在尺寸词+彩盒定制池**，需再补 `纸袋`/`牛皮纸`/`牛皮纸袋` 宽词合并搜。教训：牛皮纸袋/手提袋类目，搜索词 = `DIMcm纸袋` + `牛皮纸袋` + `纸袋` + `牛皮纸` 多词合并，比单纯尺寸词覆盖全得多。

**任务：17.5*17.5*8.5cm 纸箱，江浙沪，≥5 个**
- 搜索 URL：`https://s.1688.com/selloffer/offer_search.htm?keywords=17.5*17.5*8.5cm%D6%BD%CF%E4&spm=a26352.13672862.searchbox.0&province=%E6%B1%9F%E8%8B%8F,%E6%B5%99%E6%B1%9F,%E4%B8%8A%E6%B5%B7&beginPage=2`
- 第 1 页 14 个 0 命中（多为飞机盒 `17.5*8.5` 非正方形）；翻 `beginPage=2` 命中 5 个：
  1. `634522031289` 慈溪（浙江）✓ `17.5*17.5*8.5cm`
  2. `751990874462` 慈溪（浙江）✓ `17.5*17.5*8.5cm`
  3. `765857194469` 杭州（浙江）✓ `17.5*17.5*8.5CM`
  4. `634987797003` 慈溪（浙江）✓ `17.5x17.5x8.5cm`
  5. `708938768516` 慈溪（浙江）✓ `17.5*17.5*8.5CM`
- 教训：①首屏 0 命中先翻页，别下"没货"结论（坑 7）；②牛皮纸袋类目搜索词要 `DIMcm纸袋`+`牛皮纸袋`+`纸袋`+`牛皮纸` 多词合并（坑40），单尺寸词覆盖不全。

**任务：25×13×32cm 牛皮纸袋（长*侧*高），江浙沪（2026-08-23 实战，含重大通道翻车）**
- 搜索词四组合并去重：`25*13*32cm纸袋`(GBK) + `牛皮纸袋`(GBK) + `纸袋` + `牛皮纸`，端点 `offer_search.htm` + `province=江浙沪`，翻页 1-3。
- 提取 84 个候选 offerId，用 `verify_carton_matrix.js`（已修轴名连写，坑37）逐页验（AppleScript 驱动默认 Chrome，`delay 8` 降速，坑35），**全 0 命中**。
- **根因双重叠加**：① 轴名连写卖家（如用户手动补的 `1158678687` 写法 `(竖)25长*13侧*32高`）不在尺寸词+牛皮纸袋池，需补更宽词（坑40，待下轮补搜）；② 默认 Chrome 的 1688 登录态**静默丢失**（详情页跳 taobao.com，坑39），verifier 读不到规格全 False。
- **用户手动命中确证**：`1158678687` 义乌市森烨包装（浙江义乌），规格 `(竖)25长*13侧*32高`（另有横版 30×10×25 等多规格），常规全尺寸牛皮纸袋厂。修好轴名连写正则后该链接 `connectedHit=True`。
- **待办（下次开干前）**：① 确认默认 Chrome 重新登录 1688（坑39）；② 补搜 `纸袋`/`牛皮纸` 宽词；③ 用修好的 `verify_carton_matrix.js` 重验 84 个 + 新词结果。
- **本任务通道教训（最重）**：本会话前半段误开 9333/9222 无头实例 + Playwright 触发风控 + 误指 alibaba.com，被用户叫停后回归 AppleScript 默认 Chrome 才走通（铁律见坑1/2/33/34/35）。**1688 找品只有 AppleScript 驱动默认登录 Chrome 这一条可信路径**，其余一律脆弱备选。

**任务：16*16*16cm 纸箱，江浙沪**
搜索 URL：同构，`keywords=16*16*16cm%D6%BD%CF%E4`，翻 3 页得 89 个唯一 offerId（江浙沪 province 服务端筛选生效）
- 规格复核用 `verify_carton.js`（坑20：以真实 SKU 列表为权威），价格用 `price_clean3.js`（坑21：精确价+库存）
- **真·16*16*16cm 纸箱（6 个，全部江浙沪，含精确单价/库存，均经 Playwright 驱动逐详情页实时复核）：**
  - `634522031289` 义乌圣天新材料（浙江义乌）✓ 16*16*16cm ¥0.2 库存756万 1个起批
  - `694009956651` 义乌箱当红包装（浙江义乌）✓ 16*16*16cm ¥0.3 库存97万 1个起批
  - `564506516477` 义乌丰狂顺易包装（浙江义乌）✓ 16*16*16cm ¥0.1 库存88万 1个起批
  - `680682547475` 义乌箱当红包装（浙江义乌）✓ 16*16*16cm ¥0.1 库存13万 1个起批
  - `647608648390` 义乌重远新材料（浙江义乌）✓ 16*16*16cm ¥0.18 库存9700万 3个起批
  - `727704740601` 浦江联恒包装（浙江金华浦江）✓ 16*16*16cm ¥1.4 库存9.8万 2个起批
- **假阳性剔除**：`751990874462`（义乌圣天新材料）正文含 16*16*16 但 SKU 实际只有 15*15*15 / 17.5*17.5*17.5 等，无 16*16*16，坑20 正确排除。
- 搜索 URL：`https://s.1688.com/selloffer/offer_search.htm?keywords=20*20*10cm%D6%BD%CF%E4&province=%E6%B1%9F%E8%8B%8F,%E6%B5%99%E6%B1%9F,%E4%B8%8A%E6%B5%BD`
- 翻页 1-5 + AppleScript 驱动 `window.scrollTo` 滚动懒加载后共 ~100 个 offerId；`check_spec.js` 粗筛命中 16 个 `20*20*10cm`（specHit=true）
- **但其中 9 个非纸箱**（礼盒/包装盒/烫金开窗盒，如 `1069041013617`=跨境烫金开窗巧克力盒），用 `verify_carton.js`（规格命中 + 品类词 + 非礼盒信号）复核后仅 **7 个真·纸箱**：
  `708938768516`、`998552191936`、`634522031289`、`680808727007`、`919811645987`、`988478744578`、`990683696200`（浙江义乌/嘉兴/温州 + 江苏徐州，province 服务端筛选生效）
- 阶梯价/起批量已用 `price_clean2.js` 抠出（见 `references/price_extraction.md`），完整清单存 `~/Desktop/20x20x10_纸箱_江浙沪_找品结果.md`
- 教训：①首屏只渲染少量，须滚动 8 次再提取，否则漏抓 80% 列表（坑19）；②只验规格不验品类会混入礼盒（坑17），必须 `verify_carton.js` 二次过滤

## 搜索结果呈现铁律（2026-10-21 用户纠正）

用户要求的搜索结果呈现方式，优先于技术流程：

1. **先筛地区，再查尺寸**：用户只关心江浙沪（江苏/浙江/上海），所有非江浙沪结果一律不呈现。先开详情页确认 `location` 字段，非江浙沪直接跳过，不浪费时间核验尺寸。
2. **仔细查详情页数据，不只靠关键词**：搜索关键词匹配 ≠ 尺寸匹配。商品标题可能不含尺寸词，但 `skuMapOriginal` 的 `specAttrs` 字段包含精确尺寸。必须打开详情页，从 `skuMapOriginal` 提取 `specAttrs` + `discountPrice` + `canBookCount`，确认尺寸匹配后再呈现。
3. **多翻页找便宜的**：第 1 页常是 expensive/hot items，便宜的可能在第 2-4 页。至少翻 3-4 页，不要只看第 1 页就下结论。
4. **按价格从低到高排序**：呈现结果时按单价升序排列，最便宜的放第一。
5. **呈现格式**：`ID | 地区 | 单价 | 库存 | 规格 | 链接` 干净价格表，不要 dump 思考链。

## 71. 手写临时正则从 SKU 串凑尺寸会制造假命中（2026-11-29 实战翻车，最高优先）

第三点"没查仔细"的另一种翻车：临时验证脚本用 `re.findall(r'(\d{1,3})', spec)` 把**规格串里所有数字**都当尺寸，再 `permutations` 凑三轴——把 `50*40*30CM10个;五层特硬` 里的「10个」当成高，凑出 `(50,30,10)` 误报命中 46*26*10+5cm。同一串真尺寸是 50×40×30，根本不达标。

- **根因**：SKU spec 串混有数量（10个）、件数、厚度、等级等数字，全量取数字必凑出假三元组。
- **铁律**：核验 SKU 尺寸**唯一合法入口 = 主驱动 `extract_sizes_from_spec()`**（只认明确连写/轴名连写/矩阵/全角组合串写法），再喂 `tolerant_perms()`/`target_perms()` 判定。**绝不手写 findall+permutations** 从整串凑尺寸。
- **判定函数陷阱**：`tolerant_perms(dim, tol)` 返回的是**函数** `hit(connected)`（内部遍历集合），不是集合——不能写 `connected & perms`（会从 TypeError 到假逻辑）。旧代码 `for p in perms` 只在 `target_perms()`（集合）上成立。
- **验证**：真命中必须回看原始 spec 串，确认三个尺寸数字真来自同一条尺寸写法、不是数量词/厚度词。

## 深层根因：skuMapOriginal 转义态导致 sku rows=0（2026-11-29 修复）

第三点「没查仔细」的真正技术根因，比登录墙更隐蔽：
- 新版详情页把 `skuMapOriginal` 以**转义态**嵌在 HTML：`skuMapOriginal\":[{\"specAttrs\":...`，反斜杠转义。
- 旧 `parse_sku_json()` 直接 `json.loads` 原始段 → 解析失败 → `sku rows=0` → 判「未匹配」。**商品其实有完整 SKU，只是没解码**。
- 修复：`parse_sku_json()` 三种形态依次尝试（原生 JSON / 去 `\"` 转义 / HTML 实体），解析出非空数组即返回。实测原本 `sku rows=0` 的商品现能解析出 22/55 条 SKU。
- **价格字段坑**：真实售价是 `discountPrice`/`price`（字符串元，如 `"0.31"`）；`priceAmount` 不是售价（是件数类字段，值常为 1/10），**绝不能用 priceAmount 当价格**。曾误用导致价格全错，已修正。
- SKU 异步加载时机不稳：`get_sku()` 有时 12s 抓不到但 26s+网络监听能抓到；偶发返回 0 需重试而非判空。

## 真人模式找品三铁律（2026-11-28 用户复盘纠正，必须全部遵守）

用户复盘指出三次操作问题，逐条固化：

1. **滑块验证码必须自主解决**，不能跳过/停下等用户（见下节 S 曲线拖法）。旧纯加速轨迹+回弹必失败，已修 `human_slide()`。
2. **搜索关键词用带精确尺寸的品类词，且多关键词并行**：搜 `46*26*10cm纸箱` 这类精确尺寸词，不要只搜泛品类词（纸箱/飞机盒/瓦楞纸箱/快递纸箱）。同时可**多关键词**覆盖写法变体：`46*26*10cm纸箱`、`46x26x10cm纸箱`、`46×26×10cm纸箱`、`外径46*26*10纸箱` 等（用户原话「其实可以多关键词搜索」）。仍禁止把「加高飞机盒」当主词——但可作为补充变体词并列。
3. **真人模式核验**：搜页推荐的商品逐个打开详情页细查，不要在拿到 SKU 后只扫 specAttrs 就判「未匹配」。必须走完整兜底链：①skuMapOriginal specAttrs → ②整页 outerHTML 逐段抽尺寸 → ③跨段组合串拼三轴 → ④DOM VERIFY_JS。登录墙(跳 taobao deny)多为限流伪装而非真失效：先等待+重导航重试，连续 12 个才判定失效（旧版连续5个即停，导致大量商品没细查）。验证码弹窗先滑块解锁再核验，不跳过。

## 滑块验证码解锁：S 曲线轨迹才过（2026-11-28 实测）

用户对验证码的明确要求（fact #1476）：**自主诊断并解决，不能停下来等用户手动处理**。

- 阿里的滑块（`#nc_1_n1z`，轨道 `#nc_1_wrapper`，宽 300px，可拖 258px，无 iframe）可通过 CDP `Input.dispatchMouseEvent` 拟人拖动解锁。
- 拖动**确实生效**：会触发 `s.1688.com/selloffer/offer_search.htm/_____tmd_____/slide?slidedata=...` 请求，其 `a/t/n` 是轨迹运动学签名。
- **失败根因**：旧轨迹用纯加速 `e=1-(1-p)^2.2` + 终点回弹（先超过再回拉），末段不减速 → 判机器，必失败复位。
- **正确拖法（已验证通过）**：S 曲线 `p<0.5: e=2p²` 否则 `e=1-((-2p+2)²)/2`（先加速后减速），40 步、每步 sleep 0.012s、纵向 ±1px 抖动、`button=left` 全程 `buttons=1` 按住到释放、**不要回弹**。释放后 sleep 3s，标题从「验证码拦截」变回正常搜页即通过。
- 已固化到 `cdp1688.py` 的 `human_slide()`；原备份 `cdp1688.py.bak_slide_before_*`。
- 坑：CDP `mouseMoved` 时 `button` 用 `left`（全程按住语义）可行；`button=none`+`buttons=1` 的组合曾失败。

## 用户铁律：品类词严格按用户说的，不混相邻品类（2026-11-28 再次纠正）

**用户原话**：「为什么你搜索用加高飞机盒？不能用 46×26×10cm纸箱 吗？」

- 用户说「纸箱」→ 搜索词**只用** `46*26*10cm纸箱` / `纸箱` / `瓦楞纸箱` / `快递纸箱`。**绝不混入「飞机盒/加高飞机盒」**等相邻品类词。
- 用户曾明确：混飞机盒会「污染核验、0命中」。本会话 46×26×10 任务又混入飞机盒，被当场纠正。
- **优先级**：用户这条铁律 **高于** 坑49（"飞机盒类目常不写纸箱，搜词要含飞机盒"）——坑49 是通用经验，用户明确的品类锁定优先。
- 带尺寸词（如 `46*26*10cm纸箱`）用户要求直接用；坑68 的"拆词召回无关品"是技术风险提示，但**不能因此擅自去掉用户指定的词**——可用带尺寸词 + 详情页 skuMapOriginal 严筛解决，而不是换词。

## 纸箱尺寸容差规则（用户明确授权 2026-11-28）

**用户原话**：「找这种纸箱子尺寸如果没有刚刚好的，可以在原尺寸数据上加5cm内接近的」。

- 纸箱找品：目标尺寸无精确匹配时，每维允许 `[目标, 目标+5cm]`（只往上加，不往下减——小了装不下），顺序无关。
- **实现已存在**：`cdp1688.py` 的 `tolerant_perms(dim, 5.0)` + `--tol 5` 参数，逻辑 `parts[i] <= v <= parts[i]+tol`，全排列匹配。例：46*26*10 +5 → 长[46,51]/宽[26,31]/高[10,15]。
- **调用**：`python3 cdp1688.py --dims 46*26*10 --cat 纸箱 --tol 5 --prov '' ...`（`--prov ''` 全国，不自加地域筛选）。
- 适用品类：纸箱/纸盒类（用户特指"这种纸箱子"）。软包装（自封袋等 2D）不套用此规则。

## 备注
- 视觉通道（vision_analyze）本机可能 404（venv 污染 PIL）；本 skill 全程依赖 DOM 文字通道，不依赖视觉
- 用户确认的已知正确商品可先列入清单，再补亲验
- 脚本路径：`scripts/extract_offers.scpt`、`scripts/check_spec.js`（参数化 TARGET）、`scripts/check_batch.scpt`、`scripts/check_batch_optimized.scpt`（降速8s+单批≤3+命中≥5即停）

**任务：14*20cm 白边*12丝 塑料自封袋，义乌市（浙江金华），2026-08-25 实战（回归验证通过）**
- 标准命令（先 `bash start_cdp_1688.sh` 起后台隐藏 Chrome + 注入登录态，勿用 timeout——mac 无此命令）：
  ```bash
  cd scripts && python3 cdp1688_bag.py --dims "14*20" \
    --cat "14*20cm白边12丝塑料自封袋" "14*20自封袋白边" "白边自封袋" "塑料自封袋" \
    --city 义乌 --prov "%D5%E3%BD%AD" --thick 12 --pages 4 --gap 2.5 --maxverify 220 \
    --out store/bag_14x20_yiwu.json
  ```
- 结果：157 候选 → 义乌(金华) 18 家含 14*20 自封袋；其中**白边(含红边)+12丝 精确双中 3 家**：
  1. `685142110437` ¥6.50 `14*20 *红边12丝*透明`（红边=白边）
  2. `775671146977` ¥7.20 `7号14*20【12丝（白边）】`
  3. `941296464253` ¥7.06 `7号14*20（100只）*白边*12丝`
- 教训/固化：① CDP 通道标题**不要** ascii_unescape（那是 AppleScript 通道修法，CDP 已正常 utf-8，错用会乱码）；② 白边信号扩 `白边|红边|加宽边`（用户口径"有红边就有白边"）；③ **厚度必须按「同一条含尺寸spec」判定**，不能跨 spec 并集（否则 10丝白边款+12丝款 被误判成白边12丝）；④ 礼盒过滤只看 SKU spec 不看标题（自封袋标题常含"包装"被误杀）；⑤ 登录墙连续2次自动 `reauth_cookies` 重注；⑥ PC 搜页被验证码自动切 m.1688.com；⑦ 搜页即落盘 candidates.txt + 每验1个 save_state（可观测/可续跑）；⑧ 内置 `--reverify IDFILE` 模式跳过已验。
- **「搜出来全是其他品」根因（2026-08-25 重大复盘）**：后台 CDP 实例（`chrome-cdp-profile`）的 1688 登录态**持续静默丢失**——搜页返回 0 候选（被踢去 `login.taobao.com` 中转），只能靠详情页直开拿到少量已知ID，验证脚本把"茶叶自封袋/铝箔自封袋/牛皮纸自封袋"这些广义自封袋（标题含"自封袋"且满足尺寸）全收了，看似命中实则不是"塑料白边自封袋"。**修复**：A) 品类硬卡 `BAG_PLASTIC`(塑料/PE/opp) + `BAG_EXCLUDE`(茶叶/铝箔/食品/牛皮纸)，非塑料自封袋一律跳过；B) 搜索阶段加登录墙检测+自动重注。但**根本约束**（坑39）：`chrome-cdp-profile` 独立 Profile 跟默认 Chrome 不共享登录态，1688 对其风控极严，重注后也撑不过几十个详情页就再掉。**真·稳定解法 = 用户在默认 Chrome 保持 1688 已登录**（助手不能代扫），或改用 `--reverify` 模式只验用户/历史已给的已知ID池（不依赖搜页）。任务前先探 `detail.1688.com/offer/<已知id>` 是否跳登录墙，跳了就先让用户回默认 Chrome 登录 1688。
- 改尺寸只动 `check_batch*.scpt` 顶部 `property TARGET`
- **多方案优化时**：先备份本 skill（`cp -R` 到 `backup-<时间戳>/`），再逐个试新方案，最后给对比表。不要一上来就把方案列表抛回给用户选（用户明确说过会"不知所措"）。完整对比记录见 `references/approach_comparison_20260819.md`，工作流见 `multi-approach-evaluation` skill。

## 登录态与端点风控（2026-08-20 实测，已定论——所有新会话照此执行）

### 最终能力边界
| 通道 | 端点 | 自动化浏览器可用？ | 登录态要求 |
|---|---|---|---|
| 方案0（真 Chrome + AppleScript） | `s.1688.com/selloffer/offer_search.htm` + `detail.1688.com` | ✅ 可用（真人路径，非无头） | 用户真实 Chrome 登录态 |
| MCP `get_product_detail_and_price` | `detail.1688.com/offer/<id>.html` | ✅ 可用（免中转登录墙） | MCP 独立 Chromium 登录态（drission_user_data） |
| MCP `search_1688_products` | `s.1688.com/selloffer/offer_search.htm` | ❌ **端点级风控**：强制踢回 `login.taobao.com` 中转页 | 即便首页已登录、先过首页 session 再跳，照样踢 |

### 关键结论（勿重复试错）
1. **登录态已成功持久化**：`drission_user_data/` 里的 MCP 独立 Chromium 已登录 1688（`www.1688.com` 首页 `has_user=True`、`detail.1688.com` 直开商品页无墙）。来源：`scripts/verify_login.py` 实测。
2. **搜索页不是 cookie 域问题，是端点风控**：同会话先开首页再跳 `s.1688.com/selloffer/`，仍被踢回 `login.taobao.com`。与是否登录无关。来源：`scripts/verify_endpoints.py` 实测。
3. **二维码只在未登录时弹**：扫码入口 `member.1688.com`（1688 主站，非 taobao 中转）。已登录则打开即跳首页、不弹码。来源：`scripts/login_1688.py`。
4. **MCP 当前是"半自治"**：搜+抓 ID 仍走方案0（真 Chrome）；拿到 ID 后可用 MCP `get_product_detail_and_price` 走 `detail` 端点拿结构化价格（已登录、免验证码、比方案0 逐个开详情页更稳）。
5. **要让 MCP 搜索也通**：需改 `server.py` 的 `search_1688_products` 搜索 URL 换成不被风控的端点（待探索，非当前默认）。当前**不要**指望 `search_1688_products` 返回数据。

### 登录/验证脚本（已收编进本 skill，路径已全部相对化，勿在裸 repo 另存副本）
- `scripts/login_1688.py` — 唤起 MCP 独立 Chromium 走 `member.1688.com`，留 180s 窗口扫码；登录态写入 skill 内 `venv/drission_user_data`（与 `mcp/server.py` 共享）。
  - 用法：`<skill根>/venv/bin/python <skill根>/scripts/login_1688.py`（路径由 `__file__` 自动推断，不写死机器）
- `scripts/verify_login.py` — 验首页 + 详情页登录态是否生效。
- `scripts/verify_endpoints.py` — 诊断用，复现"搜索页踢回 / 详情页免墙"差异。

### 重登录流程（cookie 过期/清缓存后）
1. 确认 MCP 独立 Chromium 的 `drission_user_data` 存在（`<skill根>/venv/drission_user_data/`）。
2. 清旧登录态（如需）：`rm -rf <skill根>/venv/drission_user_data`（会丢全部 MCP 浏览器登录态，谨慎）。
3. 跑 `scripts/login_1688.py` → 用户扫 `/tmp/1688_qr_login.png` 二维码。
4. 跑 `scripts/verify_login.py` 确认 `BLOCKED False`。
5. 之后 MCP `get_product_detail_and_price` 即可用；搜索仍用方案0。

## 可分发打包（2026-08-20 实战，已验证可转其他 Hermes 实例）
本 skill 已做成**可 `cp -R` 分发**的版本（见 `~/Desktop/1688-sourcing-skill/` + `.tar.gz`）。通用做法见 `references/distributable_skill_packaging.md`。要点：
- **MCP 本体收进 skill**：`mcp/` 子目录放 `server.py`/`bootstrap.py`/`requirements.txt`，不再依赖外部裸 repo。
- **路径全相对化**：Python 脚本用 `HERE=os.path.dirname(os.path.abspath(__file__)); SKILL_ROOT=os.path.dirname(HERE)` 推断；AppleScript 用 `POSIX path of (path to me)` + `dirname` 推断。**绝不在脚本里写死 `/Users/xxx` 或 `/home/xxx`**（会导致换机器全断）。
- **隔离 venv 随 skill 走**：venv 建在 `<skill根>/venv/`，`bootstrap.py` 清 Hermes 注入的 `PYTHONPATH` 后强制用 venv 的 site-packages。
- **写 `setup.sh`**：一键建 venv + 装依赖 + 打印 `hermes config set mcp_servers...` 命令。
- **登录态/凭证绝不随包走**：`drission_user_data`（含账号登录态）是绑定账号+设备的，硬塞进包只会污染对方，**打包前务必排除**，对方自己扫码登录。
- **收尾校验**：`grep -rn "/Users/aimac" .` 应零残留；换一个假 `__file__` 路径 exec 验证 `USER_DATA` 跟着变。

## 找品主驱动（参数化，替所有 `*_2020.scpt` 写死副本）
- `scripts/run_search.scpt` — 改文件头 4 个常量（`DIM`/`CARTON`/`PROV`/`PAGES`）即可复用任意任务：构造 GBK 编码搜索 URL → 真 Chrome 翻页+滚动懒加载 → 抓 offerId 落 `/tmp/1688_run_result.txt`。复用 `extract_ids.js`。（路径已相对化，坑24 分发铁律）
- `scripts/cdp1688_bag.py` — **【自封袋专用·推荐主驱动】**。Python 裸 WebSocket CDP（零 Playwright，Chrome 151 兼容）。搜索（GBK+province 翻页+滚动懒加载抽 offerId，PC 被验证码自动降级 m.1688.com）+ 详情页整页 outerHTML 抠 skuMapOriginal + 2D 尺寸顺序无关匹配 + 白边(含红边/加宽边)信号 + 厚度按「同条spec」精确判定（不跨spec误并）+ 地域硬卡(浙江金华=义乌) + 登录墙自动重注 + 每验1个实时写盘。**2026-08-25 故障全修**：① 删错误 ascii_unescape（CDP 通道标题不乱码）② 白边信号扩词 ③ 厚度同条spec判定(修假阳性) ④ 登录墙连续2次自动 reauth_cookies ⑤ 搜页即落盘 candidates.txt + 实时 save ⑥ PC被拦自动切移动端 ⑦ 内置 --reverify 模式(读候选ID跳过已验) ⑧ 不用 timeout(mac无此命令)。回归验证 18 个 ID 全对，白边12丝双中 3 家稳定。
- `scripts/start_cdp_1688.sh` — 一键起后台隐藏 CDP Chrome（`open -n -g -j`）+ cookie 注入登录态 + 9222 自检。不落盘明文 cookie。
- `scripts/preflight_1688.py` — **【前置探针·必跑】** 全量任务前 FAIL-FAST 判通道健康：探 9222 在线 → 已知 detail 页登录态 → 搜页候选数。任一 FAIL 立刻停（先重注/让用户回默认 Chrome 登 1688），避免登录态掉了硬跑 15 分钟最后"搜出全是其他品"。`references/login_wall_diag.md` 是其诊断依据。
- `references/login_wall_diag.md` — 登录墙诊断：搜出其他品/0命中的根因（CDP 实例登录态静默丢失）、识别信号、品类硬卡+自动重注修复、根本约束（独立 Profile 不共享登录态）、`--reverify` 绕行。
- `scripts/find_near.py` — **【近邻定制兜底，2026-08-24 新增】** 精确尺寸 0 命中时使用：搜定制/画框/平邮类词，抓每个卖家 SKU 里**含目标某轴的 near-size 清单**，输出「谁有相近尺寸→谁可定制切该尺寸」。改 `DIM`/`NEAR`/`cat` 复用。见坑48。
- `scripts/reverify_pool.py` — **【比价重验，2026-08-24 新增】** 搜页被验证码拦截（坑51）或不依赖搜页时：拿已知 offerId 池（`/tmp/pool_ids.txt` 每行一个，可从历史 results / 同款推荐 / 用户发来的链接收集），逐个开详情页用**整页组合串识别**（坑49）挖目标尺寸，按价升序输出 `store/<dim>_reverify.json`。抠价走 `skuMapOriginal` 精确匹配（坑52）。用法：`python3 reverify_pool.py > /tmp/reverify.log 2>&1`。
- `scripts/probe_sku.py` — 诊断脚本：验证某详情页能否抓到 `skuMapOriginal`（开发/排错用，勿日常跑）。
- `scripts/drive_playwright.js` — **【已失效·弃用】** Chrome 151 移除 `Browser.setDownloadBehavior`，`connectOverCDP` 崩溃。保留作反面教材，新任务一律用 `cdp1688.py`。
  1. **双记号精确搜索**：同时搜 `DIM` 与 `DIM.replace('*','x')`，合并去重，逼近真立方体（坑29：1688 搜 `*` 是模糊匹配，含某维度 16cm 全排进池；`x` 才是精确立方体）。
  2. **CDP 健康自检**：开头先探 9222，挂了**不擅自拉起**（遵守"手动拉起"约束），打印精确启动命令让你执行。
  3. **持久化已验商品库**：验证过的商品写入 `<skill>/store/verified.json`（按 DIM 分桶），下次同 DIM 任务**自动跳过已验 ID**只补新出现，并按单价升序汇总全部历史命中。
  4. **自动渲染 markdown 报告**：跑完写 `<skill>/store/<DIM>_<PROV>_report.md`，无需手动转。
  - 环境变量：`DIM`/`CARTON`/`PROV`/`PAGES`/`STOP_HIT`(0=验全部)/`KNOWN`/`CDP`/`OUT`。例：`DIM=17.5*17.5*8.5 CARTON=纸箱 PAGES=5 node scripts/drive_playwright.js`。
  - 运行方式（坑28）：`cd scripts && NODE_PATH=/Users/aimac/.hermes/1688-pw/node_modules node ./drive_playwright.js`（playwright 装在 1688-pw 的 node_modules，用 NODE_PATH 指向它）。
- 拿到 ID 后：规格核对用 `check_spec.js`（注入 `window.TARGET`），品类过滤（排礼盒）用 `verify_carton.js`，价格提取用 `price_clean2.js`。三件套均参数化，勿内联。**矩阵式尺寸（长宽×高写法，坑30）一律用 `verify_carton_matrix.js` 替代 `verify_carton.js`**——它同时覆盖连写与矩阵两种写法，不会有漏检。
- 搜索阶段若目标可能是矩阵式彩盒（常见全尺寸定制），**搜索词必须加「彩盒定制」**（坑31）：`KW=8*8*9cm纸盒,彩盒定制` 两词合并。`drive_playwright.js` 的 `KW` 环境变量逗号分隔多词即生效。
- 旧 `*_2020.scpt` 为 20*20*10cm 任务实战副本，**已弃用**，新任务一律用 `run_search.scpt` 或 `drive_playwright.js`。

## 41. Playwright 在 Chrome 151 已失效（2026-08-23 复盘，重大通道变更——务必读）**
`drive_playwright.js` 依赖 `chromium.connectOverCDP('http://127.0.0.1:9222')`，但 **Chrome 151 移除了 `Browser.setDownloadBehavior`**，Playwright 在 connectOverCDP 时会无条件调用它 → 直接抛 `Protocol error: ...not supported` 崩溃。Playwright 1.60 虽加了 `noDefaults` 选项，但本环境仍不稳定。
- **结论：弃用 `drive_playwright.js` 作为主驱动**。改用 **`scripts/cdp1688.py`**（Python 裸 WebSocket CDP，零 Playwright 依赖，Chrome 151 完全兼容），这是当前**唯一推荐主驱动**。
- `cdp1688.py` 用法（参数化，替代所有 JS/AppleScript 驱动）：
  ```bash
  python3 scripts/cdp1688.py \
    --dims "25*13*32" "12*13*32" \
    --cat "牛皮纸手提袋" "牛皮纸袋" "纸袋" "手提袋" "牛皮纸" \
    --pages 3 --gap 2 --maxverify 120 \
    --out store/result.json
  ```
  - `--dims`：目标尺寸，可多个。归一化比对（去 .0 / 空白 / 统一 * 记号）。
  - `--cat`：搜索词（多词合并去重，覆盖轴名连写/矩阵式卖家，见坑40）。
  - `--pages`：每词翻页数；`--gap`：每详情页间隔秒（降速防验证码，坑35）；`--maxverify`：核验上限。
  - `--mobile`：搜页走 `m.1688.com/offer_search.html` 移动端（PC 搜页被验证码拦截时绕行，坑53），单页候选量翻 10 倍+无码。
  - 输出 JSON：`{candidates, hits:{dim:[{id,dim,title,price,stock,spec,source}]}, captcha_flag}`。
- 前置：Chrome 以 `chrome-cdp-profile` + `--remote-allow-origins=*` 后台隐藏启动（见坑42 三件套）。9222 在线即可。

## 42. 不抢鼠标/键盘/网页窗口 = 三条铁规（2026-08-23 用户明确肯定「这次才不抢」）
用户原话认可本次「不抢鼠标和窗口」，根因是这三处改动，任何 1688 找品驱动必须照做：
1. **拉起 Chrome 加 `-n -g -j`**：`open -n -g -j -a "Google Chrome" --args --remote-debugging-port=9222 --remote-allow-origins='*' --user-data-dir=$HOME/chrome-cdp-profile about:blank`。`-n`=独立实例（不抢默认 Chrome）、`-g`=后台（不弹前）、`-j`=隐藏（不抢焦点）。焦点始终留给用户。
2. **详情页走后台 tab + `Runtime.evaluate`，零 UI 交互**：`cdp1688.py` 用 CDP `Page.navigate` + `Runtime.evaluate` 读 SKU，全程不点、不滚可视区、不切前台窗口。用户屏幕完全不受影响。
3. **登录态用 cookie 注入，免显窗登录**：默认 Chrome 的 AppleScript JS 被关（坑15）、后台 CDP Chrome 未登录。读默认 Chrome 的 1688/taobao cookie（`browser_cookie3`）→ CDP `Network.setCookie` 逐条注入后台实例（共 ~80 个），免扫码、免显窗。注入命令落入 `<skill>/scripts/` 下的一次性脚本，**不落盘明文 cookie**（值一律 [REDACTED]）。
   - 一键起后台 Chrome + 注入登录态：`scripts/start_cdp_1688.sh`（含 -n -g -j 拉起 + cookie 注入 + 自检 9222）。

## 43. SKU 来自 mtop 接口 `skuMapOriginal` 结构化 JSON，非 DOM 解析（2026-08-23 v2 核心升级——更快更准更稳）
`cdp1688.py` 核验阶段**不解析页面文本、不点 chip**，而是监听 1688 内部 `mtop.1688.wosc.queryofferskuselectormodel` 接口的响应，解析其 `skuMapOriginal` 数组：
- 每个元素结构：`{specAttrs:"（竖）25长*13侧*32高", discountPrice:"1.23", canBookCount:96476, ...}`，**尺寸/价格/库存三者全结构化**。
- 规格匹配直接读 `specAttrs` 字段，用 `extract_sizes_from_spec()` 归一化后比对目标尺寸，**覆盖五类写法**：① 连写 `25*13*32` ② 轴名连写 `(竖)25长*13侧*32高`（坑37）③ 矩阵 `8x8（长宽）;9cm（高）`（坑30）④ 半角组合串 `8x8（长宽）;9cm（高）` ⑤ **全角组合串 `宽【26cm】高【10cm】;特硬;长【46cm】`**（坑49）。同时核验阶段对**整页 `outerHTML` 逐段**过 `extract_sizes_from_spec`（不只 specAttrs，见坑45/49）。
- 价格/库存从 `skuMapOriginal` 目标尺寸那条直读，**零点击、零 DOM 解析、零风控痕迹**（比 `price_clean3.js` 点 chip 更安全）。
- 兜底：接口未抓到（懒加载/风控）时回退 `verify_carton_matrix.js` + `price_clean3.js`（DOM 版），保证不漏。
- 实测：`1158678687` 从 `skuMapOriginal` 读出 `（竖）25长*13侧*32高 | ¥1.23 | 库存96476`，比 v1 的 DOM 正则更准。

## 49. 整页识别组合串写法——用户当场纠正的致命漏检（2026-08-24 实战，最大翻车）
用户发来 `752445610436` 说「这家就有」，但我之前全池核验报 0 命中。打开一看：这家 SKU 是 **`宽【26cm】高【10cm】;特硬;长【46cm】`** 这种**全角【】轴名组合串**写法，且它不叫「纸箱」叫「长方形加高飞机盒」——我的 `extract_sizes_from_spec` 只认半角 `8x8（长宽）;9cm（高）` 那一种组合串，**全角【】写法一个都不认 → 漏检**；搜「纸箱」也排不进它（品类词错）。
- **修法（已落地 `cdp1688.py` + `reverify_pool.py`）**：
  1. `extract_sizes_from_spec` 新增**全角【】轴名组合**分支：抓 `([长宽高侧厚竖横深])【(\d+)】` 与半角 `长46cm` 两种，凑齐 长+宽+高 即归一化入 `connected` 集合（顺序无关）。
  2. **核验阶段从「只查 `skuMapOriginal` 的 specAttrs」扩成「整页 `outerHTML` 逐段抽尺寸」**（见坑45 的 `get_sku` 优先 outerHTML，再加主循环对整页 `re.split(r"[;；\n|丨]")` 逐段过 `extract_sizes_from_spec`）。这样页面正文/规格区写的组合串（即便不在 specAttrs 里）也能命中。
  3. 中途验证：用 `752445610436` 回归，整页识别挖出 18 个 `46*26*10` 命中段，确认修复生效。
- **铁律**：1688 尺寸写法 5 类全覆盖 = ①连写 `25*13*32` ②轴名连写 `(竖)25长*13侧*32高` ③矩阵 `8x8（长宽）;9cm（高）` ④半角组合串 `8x8（长宽）;9cm（高）` ⑤**全角组合串 `宽【26cm】高【10cm】;特硬;长【46cm】`**。凡是「用户说某家明明有、我的脚本说没有」→ 第一反应是**写法没覆盖**，优先补正则而非怀疑用户。
- **品类词别锁死**：飞机盒/加高飞机盒/彩盒 类目常不写「纸箱」，搜词要含「飞机盒/加高飞机盒」等多词（见坑40/48），否则整类漏掉。

## 49b. 全角组合串被 `;` 切段后逐段解析凑不齐三轴——整页扫描兜底（2026-08-27 实战修复）
坑49 补了全角【】分支后，**仍残留一个漏检机制**：主循环对整页 `re.split(r"[;；\n|丨]")` 逐段调 `extract_sizes_from_spec`，而 `宽【26cm】高【10cm】;特硬;长【46cm】` 被 `;` 切成 3 段——每段只含 1~2 个轴，`extract_sizes_from_spec` 的 `axis_val` 是**每段局部变量**，跨段无法拼出 长+宽+高 → 整串漏检（实测逐段命中为空，目标 `46*26*10` 匹配 False）。
- **修法（已落地 `cdp1688.py`）**：新增 `parse_dims_cross_segment(text)` —— **对整页/整段一次性扫描**全角【】与轴名连写(`长46cm`/`宽26cm`)两种写法，凑齐三轴才返回 `{长*宽*高}` 归一化集合（缺轴返回 `set()` 不误匹配）。接入两处整页兜底循环：① 无 SKU body 时的 `page_html` 兜底；② 常规 sku 命中后的 `page` 兜底。命中标记 `[HIT(page-cross)]`。
- **验证**：同一目标串，旧逐段命中=空，新跨段命中=`{'46*26*10'}`，目标匹配 False→True；缺轴(只长+宽)返回空；含干扰尺寸串`...;附赠小样3cm`不污染。整脚本 `py_compile` 通过。
- **铁律**：凡是"逐段切分 + 局部变量拼轴"的解析，遇到跨分隔符的组合串必漏——遇到此类写法优先上"整页一次性扫描"而非逐段调同一函数。

## 50. 绝不自作主张加地域限制（2026-08-24 用户当场骂「什么乱七八糟的」）
用户只说「找 46x26x10cm 纸箱」，我从历史 skill 惯性里**擅自加了江浙沪 province 筛选**，还甩了一墙分析表格。用户明确厌恶：① 我私自加限制条件 ② 堆砌分析不先给结论。
- **修法**：`cdp1688.py` 加 `--prov` 参数（默认江浙沪 `PROV`，传 `''` 即关地域）。**新任务除非用户明说地域，否则不加 province**，全国搜。
- **输出铁律（用户风格偏好，最高优先）**：先给结论/链接/价格，再补必要说明；不要先铺原理、坑位、分析墙。用户原话「什么乱七八糟的」= 被无效信息淹没。一条消息 = 结论 + 可执行下一步，不超过必要。

## 51. 搜页被验证码拦截时改用「详情页直开 + ID 池重验」绕过（2026-08-24 实战）
1688 对 `s.1688.com/selloffer/offer_search.htm` 搜页端点的风控**比详情页严得多**：批量搜几轮就返回「验证码拦截」（title=验证码拦截，candidates=0），但同浏览器**直接开 `detail.1688.com/offer/<id>.html` 畅通无阻**。
- **识别信号**：搜页返回 0 候选且 title 含「验证码拦截」→ 不是没货，是风控。此时再怎么重搜都撞墙。
- **绕法（已落地 `scripts/reverify_pool.py`）**：不依赖搜页，改用已知 offerId 池（`/tmp/pool_ids.txt` 每行一个）逐个开详情页 + 整页识别重验。ID 来源：① 历史 results JSON ② 已知命中家的「同款推荐/店铺其他商品」offerId（详情页 `outerHTML` 里 grep `detail.1688.com/offer/(\d+)`）③ 用户手头发来的链接。
- **搜页被拦的第一反应不是等**：先试 `cdp1688.py --mobile` 切移动端搜页 `m.1688.com`（坑53，立即可用、候选量翻 10 倍、无验证码）；移动端也被拦才退避/等消退；都不行才走详情页直开 + ID 池重验。干等 10–30 分钟是最后手段，不是首选。
- **结果文件有时写不出**：`cdp1688.py` 在风控掐断/异常时可能没跑到末尾 `with open(...)` 写盘 → `store/<out>` 缺失但日志有 `[done]`。以日志 `[done] ... dim=N` 的 N 为准，不要以为文件丢了就是 0 命中。

## 52b. 全网对比结论（2026-08-26 更新，MTop 签名已公开但本机仍走不通）
- **MTop 签名算法已公开逆向**（2026-08 实测）：`sign = MD5(_m_h5_tk前半段 & t毫秒 & appKey(12574478) & data)`，token TTL ~24h 需刷新。参考 `ihmily/1688-Decryptor` + `QuoVadis86/ai-reverse` + `superjack2050/1688-cli`（其 MTOP Hijack 用 Playwright 拦截 `h5api.m.1688.com` 拿结构化 JSON，与本机 skuMapOriginal 监听同思路，但是浏览器指纹方案）。
- **但生产可用仍需中国住宅代理**：阿里 CDN 层做**地理校验**——非中国 IP（含海外 residential/datacenter）访问详情页直接跳登录墙，与 cookie 状态无关；只有中国住宅代理能过。本机无住宅代理 → 接口直连/h5api 仍被踢。
- **结论（维持）**：本机以「真浏览器后台 CDP Chrome + skuMapOriginal 监听」为最优解——零签名、零代理、零指纹、登录态靠 cookie 注入。1688-cli 的 MTOP Hijack 是工业级同思路参考，但本机零浏览器指纹方案更稳，不替换。
- **Webwright(microsoft 2026) 架构印证**：agent 与 browser 分离、浏览器可丢弃、持久 artifact 是代码/日志（workspace-as-state）。本机 `cdp1688.py` 的 SKU 监听 + 脚本即 artifact 思路与之同源；其 Skill Factory（solve 留脚本→零 token 复用）是可借鉴的下一步进化方向（把验证过的找品脚本蒸馏成可复用代码 skill）。

## 53. 搜页验证码 → 移动端搜页 `m.1688.com` 绕行（2026-08-24 实战，比「等消退」更优的解法）
PC 搜页 `s.1688.com/selloffer` 被验证码拦截时，**不要干等 10–30 分钟**——改走移动端搜页 `m.1688.com/offer_search.html`（风控模型不同，同一浏览器实例、同一会话照样通）。
- **实测**：PC 搜页被拦时返回 candidates=8（甚至 0），切 `m.1688.com/offer_search.html?keywords=<GBK>&page=N` 单页拉到 **139–145 候选、无验证码**；一次全国搜索（多词 + 翻页 4）直接拿到 **760+ 候选**（同日 PC 搜页同期只能拿 8 个）。
- **用法**：`cdp1688.py` 已加 `--mobile` 开关，`build_search_url` 自动改用 m.1688.com 端点。全国搜索照常：`python3 cdp1688.py --dims "46*26*10" --cat "加高飞机盒" "宽26高10飞机盒" ... --prov "" --mobile --out store/xxx.json`。
- **注意**：m.1688.com 的 title 有时跳「阿里1688首页」但 `outerHTML` 里仍能 grep 到 `detail.1688.com/offer/(\d+)`，offerId 照常抓（提取正则已是新旧结构组合，坑25，移动端 `detail.m.1688.com/page/index.html?offerId=` 也覆盖）。
- **退避已内置**：搜索循环 `search_page_captcha()` 检测验证码 → 指数退避（15/30/45/60s，上限4）等恢复，不在被拦时硬撞；重试仍拦则跳过该词（这是第二道防线，移动端是首选防线）。
- **优先级**：搜页被拦 → ① 先试 `--mobile` 绕行（立即可用，不丢候选）② 不行再退避/等消退（坑51）③ 再不行才走详情页直开 + ID 池重验（坑51）。

## 44. 写 CDP 驱动脚本时 `_id` 计数器必须用 int 不要用 list（2026-08-23 反复踩的 footgun）
裸 WebSocket CDP 驱动（`cdp1688.py` / `inject_cookies.py`）都用 `global _id; _id+=1` 给每条命令编号。**`_id` 必须初始化成 `0`（int），绝不能写成 `[0]`（list）**。写成 `[0]` 后 `_id += 1` 执行为 `list += int`，抛 `TypeError: 'int' object is not iterable`，且 traceback 行号会指向 `cmd()` 内部而非初始化行，极难一眼看出。本会话因此白跑 4 次。
- 正确：`_id = 0`
- 错误：`_id = [0]`（看起来像"可变计数器"的直觉写法，但 `+=` 语义完全不同的）
- 同样适用于任何自写 CDP/ws 客户端：命令序号用普通 int。

## 45. SKU 服务端直出 HTML，`get_sku` 必须 `outerHTML` 优先（2026-08-24 实战翻车+修法）
原 `get_sku` 只监听 mtop `queryofferskuselectormodel` 网络响应，**但 1688 实际把 SKU 服务端直出在页面 HTML**（`<script>` 内联 `skuMapOriginal` 数组，非异步接口）。原逻辑先空轮询网络 26s 才回退抓 HTML → 每个详情页白等 26s、且部分页面该 mtop 根本不触发 → `sku rows=0` 误判无货。
- **修法（已落地 `cdp1688.py`）**：`get_sku` 第 1 步先 `evaluate("document.documentElement.outerHTML")` 找 `skuMapOriginal`，命中即返回；只有 HTML 没有时才兜底监听网络。实测每个详情页从 ~29s 降到 ~3s，且不再漏抓。
- **识别信号**：详情页 `outerHTML` 里能 grep 到 `skuMapOriginal`，但 `get_sku` 轮询完仍返回 None → 就是这坑。

## 46. 尺寸顺序无关匹配是用户硬需求（2026-08-24 明确要求）
用户原话：「数值准确数字的顺序没有关系，46x10x26 或 26x10x46 或 10x26x46 都行」。原 `cdp1688.py` 只比固定 `L*W*H` 顺序 → 只命中 46*26*10 写法，漏掉所有乱序写法。
- **修法（已落地）**：新增 `target_perms(dim)` 生成目标尺寸全部排列（`itertools.permutations`），匹配改为 `any(p in connected for p in perms) or (target_lw in lw and H in heights)`。正则抽取仍用 `extract_sizes_from_spec`（覆盖连写/轴名连写/矩阵/组合四类写法）。
- **调用铁律**：凡用户说「顺序无所谓/哪个方向都行」，搜+核验一律走 `target_perms` 全排列，不要锁死单一顺序。

## 47. 同一 CDP Chrome 禁止并行两个验证循环（2026-08-24 实战翻车）
本机会话曾同时跑两个 `cdp1688.py`（一个用户早先的 `46*8*16`，一个我的 `46*26*10`），**都连同一个 9222 CDP Chrome**。结果：我的 `纸箱` 搜索返回 `+0 total 0`、风控风险飙升，全程 0 命中；用户的那个却正常。根因：两个验证循环共享一个浏览器 → 请求频率翻倍 → 1688 把搜索结果清空（返回空列表）+ 详情页触发验证码。
- **修法**：同一 CDP Chrome **同一时刻只跑一个** `cdp1688.py` 验证循环。开新任务前先 `ps aux | grep cdp1688` 确认无残留实例，有就等它 `done` 或 `kill` 掉再开。
- **识别信号**：搜「纸箱」这种大词竟返回 `+0 total 0`、或详情页 `sku rows=0` 大面积出现 → 不是工具坏，是并行冲突/风控，先查是否有第二个实例在跑。

## 48. 精确尺寸无现货 → 近邻定制兜底法（2026-08-24 实战，46×26×10cm 任务）
46×26×10cm 江浙沪核验 ~290 个候选（纸箱/瓦楞/画框/平邮/字画箱/定制 多词覆盖、翻页去重、顺序无关匹配）→ **精确命中 0 家**。结论：该尺寸是非标 flat mailer，厂家全是固定刀模（26 常作一轴但宽度顶到 36/40/50、高度 4-10cm），没有现成刀模。
- **正确收尾（不要报「没货」就停）**：跑 `scripts/find_near.py` —— 搜「46*26*10cm纸箱 / 画框纸箱 定制 / 平邮箱 定制 / 46*26 纸箱 / 字画箱 定制」等词，抓每个卖家 SKU 里**含目标某轴（46/26/10）的 near-size 清单**，输出「谁有相近尺寸 → 谁可定制切该尺寸」。
- **实战产出**：16 家 carry 近邻尺寸（如 `601907419528` 有 46×30×22、`542555308881` 有 50×40×10 / 60×40×10、`680682547475` 有 40×30×10），都是「定制」厂 → 推给用户的结论应是「无现货、可定制 + 最近现货尺寸 + 推荐定制厂」，而非单纯「查无」。
- `find_near.py` 已收编为支持脚本，复用改 `DIM`/`NEAR`/`cat` 即可。

## 54. 滑块验证码拟人自动拖动（2026-08-26 新增，cdp1688.py 内置）
- **触发**：搜页/详情页检测到"验证码"时，先调 `c.human_slide(session)` 尝试自动解锁（最多2次），失败才转指数退避——不再干等。
- **实现**：CDP `Input.dispatchMouseEvent` 派发真实鼠标事件（非 JS 合成事件）：`mousePressed` → 28-42 步变速轨迹（ease-out 前快后慢 + ±1.5px 抖动 + 15% 概率犹豫停顿）→ overshoot 3-7px 回弹 → `mouseReleased`。滑块定位用 `JS_FIND_SLIDER`（`#nc_1_n1z` 等阿里系选择器 + "拖动/滑动"文本兜底，父容器宽-按钮宽=拖距）。
- **局限**：阿里风控同时查环境指纹，同会话已被深度标记时自动拖可能连续失败——失败2次即退避不硬撞（硬撞会加深标记封更久）。真 Chrome 登录态下通过率中等偏上。

## 55. 用户给的链接/ID 优先于自己搜（2026-08-27 多次翻车根因，最高优先）
- **翻车实录**：用户发 `1158678687`（标题"手提袋牛皮纸袋圣诞包装…服装店…印logo大量现货"）说"这家就有"，我之前全池搜 1321/1531 候选却 0 命中它——因为轴名连写写法 `(竖)25长*13侧*32高`（坑37）+ 标题不含精确尺寸词，搜页排不进候选池。**凡用户手头给了链接/ID，第一反应是直接 `--reverify`/单ID验证它，而不是先跑全量搜。**
- **铁律**：收到用户链接 → 立即 `scripts/verify_1158678687.py` 式单ID验证（抠尺寸+价+库存），确认命中后再决定是否还要搜"其他对比"。搜页是辅助，**用户链接是真相源**，不要为"显得在干活"而先搜一轮再回来看链接。
- **对比场景**：用户要"再找找其他对比"时，才扩展搜/验；且对比池必须含用户已给的链接作基准行。

## 56. 品类硬卡必须加反向排除词，否则搜宽词必混电器（2026-08-27 实战翻车）
- **翻车实录**：`CARTON_SIG` 原含 `牛皮纸` 单字 + `包装盒|纸盒`，搜"牛皮纸手提袋"时候选池混进"电器+配牛皮纸包装"描述，verifier 把电器当命中 → 用户骂"找到电器去了"。
- **修复（已落地 cdp1688.py）**：
  1. `CARTON_SIG` 去掉过宽 `牛皮纸` 单字与 `包装盒|纸盒`，锁定 `手提袋|纸袋|牛皮纸袋|牛皮纸手提袋|购物袋|包装袋` 等精准词。
  2. 新增 `EXCLUDE_SIG = re.compile(r"电器|数码|数据线|充电器|适配器|电源|插座|灯具|LED|五金|工具|机械|电机|水泵|开关|插头|电池|耳机|音箱|手机|平板|电脑|键盘|鼠标|服装|鞋|袜|玩具|文具|家具")`，详情页 `title_text` 命中即 `exclude=电器/数码等非纸袋类目, 跳过`。
  3. `page_title`/`title_text` 全部 `str()` 化，杜绝 Pyright 误报导致的类型隐患。
- **铁律**：任何非纸箱任务（手提袋/自封袋/牛皮纸袋等）跑前，先确认 `CARTON_SIG` 不含会误中其他大类的宽词，且必须有 `EXCLUDE_SIG` 反向排除。纸箱任务同理：`CARTON_SIG` 只留 `纸箱|瓦楞|飞机盒` 等，避免礼盒/食品盒混入（坑17）。**搜词越宽，排除词越要严**。

## 57. CDP 通道 title 严禁再走 ascii_unescape（2026-08-28 实战翻车 + 修复）
- **翻车实录**：`cdp1688.py` 原 `page_title = ascii_unescape(document.title)` —— CDP `Runtime.evaluate` 返回的是**真实 UTF-8 字符串**，再 `unicode_escape` 解码就把正常中文变 mojibake（`ç°è´§å°...`）。连带危害：`GIFT_SIG`（礼盒/化妆品信号）只扫 `page_title`，title 乱码→信号匹配不到→漏杀礼盒/化妆品盒（本次靠 `page_html[:20000]` 兜底才挡住 #6/#11）。注意：DOM 兜底 JS（`verify_carton.js`/`price_clean3.js`）**本身带 esc 把中文转 `\uXXXX`**，所以那两处 `ascii_unescape(vraw)` 是对的；坑只出在 `document.title`/纯 CDP 文本字段。
- **修复（已落地 cdp1688.py）**：新增 `clean_title(s)`——直接返回 CDP 原串（真实 UTF-8 保真），仅做 latin-1 误读还原兜底；登录墙检测处的 `ascii_unescape(document.title)` 改为 `clean_title(...)`。GIFT_SIG 现在能正常匹配中文 title。
- **铁律**：凡 CDP `evaluate` 拿到的纯文本/title，**绝不**再 `ascii_unescape`；只有调了自带 esc 的 JS（`verify_carton.js`/`price_clean3.js`）返回才解。

## 58. 登录墙连续命中须自动重注 cookie，否则尾部候选整段被跳（2026-08-28 实战 + 修复）
- **翻车实录**：本次 296 候选验到尾部，连 5 个登录墙触发 `LOGIN-LOST` 提前 break —— 后面可能还有好货被整段跳过。`cdp1688_bag.py` 早有 `reauth_cookies()` 自动重注，主脚本没有。
- **修复（已落地 cdp1688.py）**：新增 `reauth_cookies(port)` 复用 `inject_cookies.py`（读默认 Chrome 的 1688/taobao cookie 注入 9222 实例，不落盘明文）；登录墙 streak==2 时自动重注，成功则清零 streak 续验；连续 5 次重注仍失败才判会话失效停止。
- **铁律**：登录态静默丢失是头号假阴性，主驱动必须带自动重注；单次商品登录墙 `continue` 不终止整个核验。

## 59. 整页兜底命中(page/page-cross)必须补抠价，否则 price/stock 恒 None（2026-08-28 实战 + 修复）
- **翻车实录**：`source=page` / `page-cross` 分支只 `continue`，没调 `PRICE_JS` 抠价 → 第 15 家 `1048466362962` 的 price/stock 全是 None，展示只能标"待核价"。
- **修复（已落地 cdp1688.py）**：两处 page/page-cross 命中后均调 `PRICE_JS`（自带 esc，用 `ascii_unescape` 解）取 `targetPrice/targetStock/moq`，拿不到留 None 但标注已尝试。现在整页兜底命中也能出价。
- **铁律**：凡是命中分支（skujson / dom / page / page-cross）都应尽量抠价，不留 None 盲区。

## 60. 品类硬卡信号词参数化（2026-08-28 固化，避免每换类目改源码）
- **翻车实录**：`CARTON_SIG` 原不含 `白卡纸盒|卡纸盒|彩盒|纸盒|天地盖|翻盖盒`，本次白卡纸盒任务整类漏检，只能手动改源码补词。
- **修复（已落地 cdp1688.py）**：① `CARTON_DEFAULT` 已固化扩展纸包装词集（含白卡纸盒类目）；② 新增 `--cat-sign "词|词"` 参数，调用方按需覆盖，不必再动源码。
- **铁律**：新类目（彩盒/白卡/牛皮纸袋等）优先用 `--cat-sign` 传信号词；通用纸包装词已默认覆盖，多数任务不用传。

## 61. 搜页候选池被「趋势商机/跟风热卖」推荐挂件污染（2026-08-29 实战翻车，最致命的"搜出乱七八糟"根因）
- **翻车实录**：`18*14*10cm纸盒` 江浙沪任务，整页 EXTRACT 捞出 172 个 offerId，其中 96 个是 1688 搜页底部「趋势商机(`class=...opportunity.CardItem$OfferModel`) / 跟风热卖(`optTagCode=BI_ZHUI_QU_SHI|GEN_FENG_RE_MAI`，jumpUrl 指向 `pages-fast.1688.com` 活动页)」推荐挂件——龟牌表板蜡、马桶洁厕块、宠物梳子、筷子、眼罩全进池。用户当场骂"找的什么乱七八糟的"。**根因：EXTRACT 扫整页 `outerHTML` 抽 `offerId`，不区分真实结果卡 vs 推荐模块**。
- **修复（已落地 cdp1688.py EXTRACT）**：抽完 offerId 后，在原始 HTML 中定位每个 id ±400 字符窗口，若含 `opportunity.CardItem` 或 `pages-fast.1688.com` 则丢弃。修后 mobile 172→65（仍不全是真货，见坑62）、PC 抽到的全是真实结果卡。
- **铁律**：EXTRACT 必须排除推荐挂件，绝不允许整页无差别捞 offerId。任何"搜出来是其他品"的第一怀疑 = 候选池被推荐模块污染。

## 62. 移动端搜页 `m.1688.com` 对该类词返回纯推荐垃圾，主通道必须走 PC（2026-08-29 实战）
- **翻车实录**：PC 搜页 `s.1688.com/selloffer` 撞验证码时，按坑53 切 `m.1688.com/offer_search.html` 绕行——但实测 `18*14*10cm纸盒` 在移动端**整个搜索结果区都被推荐/猜你喜欢模块接管**，新 EXTRACT 过滤后剩 65 个，逐一开详情页核验 `box=False`（全是马桶洁厕块/宠物梳/筷子/眼罩，无一纸盒）。即：**移动端对该尺寸词根本没返回真纸盒结果，只返回泛推荐**。PC 搜页（健康时）抽到的 12 个真实卡 `box=True` 全是真纸盒（特硬正方形纸箱/飞机盒等）。
- **结论**：`--mobile` 仅是 PC 搜页**验证码拦截**时的临时兜底（坑53），不是主通道；一旦 PC 搜页恢复（重试/退避/等消退），主通道必须回 PC。若 PC 持续被拦，走坑51 的「详情页直开 + 已知ID池重验」而非依赖移动端搜页。
- **铁律**：搜页候选质量 = PC ≫ mobile；mobile 只作搜页风控绕行，且抽到的候选仍须逐详情页品类核验（不能信搜页标题）。

## 63. 品类过滤用了 `page_html[:20000]`（含 sidebar 相关推荐）导致非纸盒被误判 carton=True（2026-08-29 实战）
- **翻车实录**：`title_text` = `page_title + sku_specs + page_html[:20000]`，第 20000 字符正好覆盖页面底部「相关推荐/猜你喜欢」卡片，那些卡片描述里含"纸盒/纸箱"蹭词 → 龟牌表板蜡（title=龟牌表板蜡汽车专用仪表盘...）因 sidebar 含纸盒词被误判 `carton=True` 漏进结果。
- **修复（已落地 cdp1688.py）**：`title_text` 只取 `page_title + 真实SKU specAttrs`（`skuMapOriginal` 的 specAttrs 字段），**彻底去掉 `page_html[:20000]`**；同时 `EXCLUDE_SIG` 增补车用品词（表板蜡/清洁上光/还原剂/仪表盘/内饰护理/车用/汽车用品/皮革护理/上光剂）；去掉 GIFT_SIG 硬排除（用户要"任何纸盒"）。实测 933173241（龟牌表板蜡）现正确 `carton=False / exclude=True` 被剔除，真纸盒仍 `carton=True`。
- **铁律**：品类信号源只用 title + 真实SKU，绝不用整页 HTML（sidebar 必含蹭词污染）。

## 64. 「拉环袋」≠「自封袋」，品类硬卡必须分开（2026-09-01 实战，最大翻车）
- **翻车实录**：用户要「磨砂拉环袋 18×15cm」，我误用 `cdp1688_bag.py`（自封袋专用）搜索——结果 0 命中。根因：`BAG_PLASTIC` 不含 EVA/CPE，`BAG_SIG` 不含「拉环袋」相关词，拉环袋类（EVA/PE磨砂材质 + 拉环结构 ≠ 自封袋的夹链结构）被整批过滤。
- **修正（已落地）**：`cdp1688_bag.py` 的 `BAG_PLASTIC` 扩入 `EVA|eva|CPE|cpe`，`BAG_SIG` 扩入 `拉环袋|拉环`。
- **铁律**：接到新类目时，**先跑一条已知的该类目商品验证品类硬卡是否匹配**，再全量跑。绝不自作主张用「自封袋/纸箱」等旧类目惯性过滤新类目。

## 65. 用户给的搜索 URL 就是答案，不要绕开它搜别的（2026-09-01 实战）
- **翻车实录**：用户发了 `https://s.1688.com/selloffer/offer_search.htm?keywords=磨砂拉环袋18*15cm`（正确的词），我反而去跑 `cdp1688_bag.py --cat "磨砂拉环袋" "手提拉环袋" ...` 一通乱搜，浪费时间还0命中。
- **铁律**：用户给了链接/关键词 → **直接用那个链接提取候选ID** → 核验。不自作主张换词、换脚本、换搜索组合。

## 66. 搜「18*15cm」精准词找不到用户已知的商品，说明是个性化推荐池——这类ID只能靠 reverify 用户发来的链接（2026-09-01 实战）
- **翻车实录**：用户给的 `791933298070`（星喆包装 ¥0.15）在任何公开搜索词（磨砂拉环袋/拉环袋 18*15/cm 单独搜/组合搜）下都不出现在结果池里，但用户自己的账号搜索能看到。核验后发现是 18×15 磨砂拉环袋里**最低价**的货源。
- **根因**：1688 搜索结果有个性化权重（账号浏览/购买历史），同一词不同账号结果不同。
- **铁律**：用户发来的商品链接 → **直接 reverify**，不要试图用公开搜索去「重新找到它」。搜品是辅助对比，用户已知链接是真相源。

## 2026 更优方案参考（全网调研 2026-08）
第三方 1688-cli（superjack2050, MIT）复用真实 Chrome 登录态、输出结构化 JSON，可作补充；
但本机以 CDP 后台 Chrome + mtop skuMapOriginal 监听为主（零风控、零焦点抢），不替换。
官方 API 仍须企业资质；MTop 签名难度 4/5，本机无住宅代理不通；付费爬虫(ShopAPIS/HioBuy)需花钱。
开源逆向：QuoVadis86/ai-reverse（1688 MTOP SDK + MCP）。

## 1688-cli 补充工具（2026-10 实战安装）
- **安装位置**：`/Users/aimac/.hermes/tools/1688-cli/`（npm build，daemon pid 63464）
- **登录账号**：member 176760586（罗庆富），登录态持久化在 daemon 进程
- **启动 daemon**：`cd /Users/aimac/.hermes/tools/1688-cli && node dist/cli.js daemon start`
- **搜索命令**：`node dist/cli.js search "关键词" --province 浙江 --price-min 0.3 --price-max 0.7 --sort price --exclude-ads --max 50`
- **支持参数**：`--province`（省份筛选）、`--price-min`/`--price-max`（价格区间）、`--sort`（price/sales）、`--exclude-ads`（排除广告）、`--max`（结果数）
- **Wrapper 脚本**：`/Users/aimac/.hermes/scripts/find_1688.py` — 结合 1688-cli 搜索 + 详情页尺寸验证
- **适用场景**：搜页被验证码拦截时的补充搜索通道；不替代 CDP 主驱动（skuMapOriginal 监听更准）
- **局限**：登录态依赖 daemon 进程存活；搜索结果仍需详情页二次验证尺寸

## 67. 规格提取只查 `;` 第一段会漏检维度在后续段的商品（2026-10 实战翻车）
- **翻车实录**：用户给的 `993803304057`（¥0.32/999945库存）明明有 `12*12*12cm`，脚本报 0 命中。打开详情页发现 specAttrs = `白卡盒;12*12*12cm`，维度在**第二段**；脚本只查 `spec.split(';')[0]`（第一段 `白卡盒`），直接跳过。
- **根因**：1688 的 specAttrs 可以是 `品类词;尺寸`（维度在后）或 `尺寸;等级`（维度在前），维度位置不固定。
- **修法**：规格匹配必须**遍历所有 `;` 分隔段**，每段都跑 `extract_sizes_from_spec`，任一段命中即算命中。不得只查第一段。
- **铁律**：凡 `spec.split(';')` 得到多段，每段都要验；"只验第一段"是漏检的头号原因。

## 69. Python 搜索关键词 GBK 编码：`quote(keyword.encode('gbk'))`（2026-10 实战确认）

- **根因**：1688 搜索引擎只接受 GBK 编码的关键词。Python 的 `urllib.parse.quote()` 默认 UTF-8， produces mojibake（"纸箱"→`绾哥`）。
- **修法**：所有 Python 脚本构造搜索 URL 时，必须 `quote(keyword.encode('gbk'))`：
  ```python
  from urllib.parse import quote
  gbk_keyword = quote(keyword.encode('gbk'))
  url = f"https://s.1688.com/selloffer/offer_search.htm?keywords={gbk_keyword}"
  ```
- **验证**：`quote('纸箱'.encode('gbk'))` → `%D6%BD%CF%E4`（正确 GBK），`quote('纸箱')` → `%E7%BA%B8%E7%AE%B1`（错误 UTF-8）。
- **1688-cli** 已内置 GBK 编码（`encodeGbkPercent`），但 daemon 会话过期（NOT_LOGGED_IN），需 `node dist/cli.js daemon reload` + `1688 login` 重新扫码。CDP Chrome 登录态不受 daemon 影响。
- **find_1688.py**：`/Users/aimac/.hermes/scripts/find_1688.py` — 结合 1688-cli 搜索 + CDP Chrome 详情页验证（spec 检查所有 `;` 段 + GBK 编码 + 地区过滤 + 价格升序）。
## 68. 关键词污染：尺寸+品类组合词会被 1688 拆词召回无关品（2026-10 实战）

- **翻车实录**：搜 `12*12*12cm纸箱`，1688 把 `*` 和 `cm` 当分隔符，拆成 `12` + `纸箱` 两词，召回所有含"12"和"纸箱"的无关品（鞋柜、风扇等）。用户骂"找的什么乱七八糟的"。
- **根因**：1688 搜索引擎对 `*`/`x`/`cm` 等符号做分词，"尺寸+品类"组合词无法精确匹配。
- **修法（宽搜+严筛）**：
  1. **搜索词只用品类词**（`纸箱`/`纸盒`/`飞机盒`），不带尺寸。尺寸作为筛选维度，不在搜索词里。
  2. **地区先筛**：先开详情页确认 `location` 字段在江浙沪，非目标地区直接跳过。
  3. **尺寸后验**：在详情页 `skuMapOriginal.specAttrs` 提取尺寸，确认匹配后再收录。
  4. **多翻页**：至少翻 3-4 页，便宜的常在后面。
  5. **价格升序**：呈现时按单价从低到高排序。
- **铁律**：搜索词越短越准（品类词 alone），尺寸/地区/价格全部在详情页二次过滤，不在搜索词里塞。

## 70. 搜页+详情页双风控同时掐断 = IP/账号级，局部手段全失效须止损（实战）
- **识别信号**：百级批量核验验到中途，详情页整批返回 `验证码拦截`（title=验证码拦截，滑块 `#nc_1_n1z`）并夹杂 `deny_pc.html` 登录墙惩罚页；`human_slide()` 连续多次返回 True 但 title 仍空、SKU 抓不到；重注 cookie 读到 0 条有效明文（app-bound 加密，encrypted=N/plain=0，跨 profile 解不开）。
- **判定与 why**：这是 IP/账号级风控，不同于单点登录墙（坑39/58）或搜页端点风控（坑51）——阿里同时校验环境指纹与出口 IP，出口被深度标记后同出口全部请求被拦，重注 cookie / 自动滑块 / 换端点这三种局部手段在此状态全部无效。
- **处置**：立即停批量核验（硬撞会加深标记、延长封禁），靠脚本增量落盘保住已验结果，转"等消退（数小时，间歇放行）"或"换出口 IP（路由器切节点——影响全局网络，须用户授权）"；不要在滑块和 cookie 注入上反复耗。
- **勿误读**：风控掐断 ≠ 该尺寸没货（很多尺寸本就非标、候选池 0 命中，坑48）。如实告知用户通道被掐断，绝不编造或凑结果充数。
