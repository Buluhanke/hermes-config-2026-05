---
name: jd-sales-research
description: 'Use when 查京东销量/月销/评价数，选不被封的取数方案。'
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [jd, sales, api, anti-ban]
---

# JD 销量取数（不被封方案）

## When to Use
用户要查京东商品销量/月销量/评价数，或问如何不被封控地取京东数据时触发。

## 关键事实
- 京东商品页自 2021 起**不再展示真实销量**，页面只有「评价数」（ cumulative comment count）。
- 真正的「月销量 monthSales」只在**京东联盟 API**（`jd.union.open.goods.detail.query`）里，且是联盟口径的**预估值/区间**，非精确实销。
- JOS 商家 API（`jingdong.item.read.get`）数据最全但需企业资质+店铺授权，个人开发者用不了。

## 2026-11-30 实测：裸 HTTP 接口全被 IP 级 WAF 封
| 接口 | 结果 |
|---|---|
| `club.jd.com/comment/productCommentSummaries.action` | HTTP 444 The Request Forbidden |
| `club.jd.com/comment/productPageComments.action` | HTTP 444 |
| `wq.jd.com/commodity/comment/getcommentlist` | HTTP 403（真实前端用的就是它） |
| `p.3.cn/prices/mgets` | 连接超时 |
| `search.jd.com/Search` | 「京东验证」页（验证码） |
| `so.m.jd.com/ware/searchList.action` | HTTP 403 |
| `item-soa.jd.com/getWareBusiness` | 返回引导页（非数据） |
| `api.m.jd.com/client.action?functionId=wareBusiness` | `{"code":"1","echo":"no access"}` |
| `item.m.jd.com/product/{sku}.html` | ✅ 200 完整HTML，但评价数是异步渲染，静态HTML无值 |

结论：**换 UA / 加 Referer / 改参数都无效，这是 IP 级封控**，不是代码 bug。裸爬虫方案在此环境不可用。

## 四档方案（按稳定性排序）
1. **京东联盟官方 API（首选）**：`api.jd.com/routerjson`，method=`jd.union.open.goods.detail.query`，实名注册即可申请，个人可用，免费。返回 monthSales/券后价/佣金/好评率。签名＝参数按ASCII升序拼 `appsecret + k+v + appsecret` 后 MD5 大写；时间戳误差需 <3min。网关实测可达（无 appkey 返回 code 10001 结构化错误，非 WAF）。缺点：价格是推广价非实时价、无精准库存。
2. **第三方封装 API**（如 jzl.com 极致了）：约 0.022 元/次，传 skuId 直接返回总销量/近30天销量/券后价/库存，开箱即用，适合竞品监控。需付费+key。
3. **已登录真实浏览器 CDP 渲染**：复用用户常驻 headful Chrome 登录态，走 `item.m.jd.com` 页面渲染后读评价数（`evalNo2` DOM），不走被封的评论接口。灰色方案、维护成本高；本机 9222/9333 需先在线。注意禁止新开无头实例/抢焦点。
4. **住宅代理池+降频爬虫**：不推荐，成功率低+合规风险。

## 审核时长（2026-11-30 联网调研）
| 阶段 | 时长 |
|---|---|
| 实名认证 | 个人 1-2小时~1工作日；企业（营业执照）1-3 工作日 |
| 创建应用拿 AppKey/Secret | 10分钟~1天（个人很快） |
| 接口权限审核 | 1-3 工作日；基础接口快至 1-2 小时，慢则 1-2 周 |

**总账：顺利 1-3 工作日；材料不全 / 卡网站验证则 1-2 周。**

## 申请卡点（比时长更要命）
- **2026-08 实测帖**：京东联盟程序化 API 要**企业号 + 工信部备案网站**；个人号只能走「京粉」分享链接，调不了 `jd.union.open.goods.query`。无备案域名会在网站验证环节被卡。
- **平台迁移**：宙斯（JOS）2026-06-25 停新增、08-30 关闭；联盟独立入口改到 `union.jd.com/openplatform`（原 `jos.jd.com/jdunion` 的联盟业务已迁出）。
- 用途描述写具体（如「商品选品分析/价格监控，非商用」），别写「测试」；每月 1-5 号是审核高峰，错峰提交；工作日 9:00-18:00 提交最快。
- 若用户无备案域名 → 方案1 卡住，直接推方案2（第三方付费 API，当天可用）。

## 2026-11-30 浏览器方式实测（重要）
**Playwright 独立浏览器**：首次打开商品页成功（标题/店铺/预约数可拿），但连续 2-3 次即跳 `cfe.m.jd.com/privatedomain/risk_handler` 验证页→登录墙；冷却 45s 后仍验证。根因＝无登录态 + 数据中心指纹。不可用。
**复用已登录实例（9333，`~/.chrome_1688_scraper`）**：该 profile 的 `Default/Default/Cookies` 含 21 个 jd.com cookie（token/__jda/ipLoc-djd 等）。用 `start_cdp_1688.sh` 后台拉起（不抢焦点）后，CDP 开茅台预约页**不触发验证**（isVerify:false，能读页面）——登录态生效。但换普通在售 SKU 仍跳登录墙。结论：登录态可解风控，但京东对商品页评价数是异步接口 `wq.jd.com`（403），且部分 SKU 强制登录；浏览器方式只能稳定拿商品页静态字段，**拿不到评价数/销量**。
**浏览器 CDP 实现要点**：`/json/new` 在 Chrome 158 返回 405，用 browser-ws 的 `Target.createTarget`；`/json/list` 取新 tab 的 ws；每查完立即 `Target.closeTarget`，低频 sleep≥3s。
**最终结论**：浏览器方式在本机只能拿静态页数据，拿不到销量/评价数。要销量只能用官方 API（需备案域名）或第三方付费 API。别在浏览器方式上继续耗。

## 多平台扩展（2026-11-30，京东→拼多多/抖音/淘宝等）
用户需求从单平台销量扩大到「多平台销量 + 热销品选品」。调研结论：
- **爬虫/浏览器方式在多平台同样走不通**：京东已实测被封；拼多多反爬更强（字体反爬+验证码，采集失败率>40%）、抖音内容/电商接口分离且需小店资质、淘宝数据加密。手工维护 N 个平台的风控/签名不现实。
- **官方 API 各家都要单独申请**：京东联盟、淘宝开放平台(open.taobao.com)、拼多多开放平台(open.pinduoduo.com，企业实名，个人权限极少)、抖店(op.jinritemai.com，企业+IP白名单)。拼多多 287 接口但企业门槛，抖音 710+ 接口但个人无法调。
- **第三方聚合 API 是唯一一次接入覆盖全平台的方案**（推荐）：
  - 极致了数据 jzl.com：覆盖淘宝/天猫/京东/拼多多/1688/抖店/快手/小红书/美团 + 跨境，统一 JSON，字段含销量(总/近30天)/价格(售价/促销/券后)/库存/评价/SKU。新用户有免费试用额度。
  - 万邦 onebound.cn：API 列表最全（item_get/item_search/item_review 等），A类标准接口 0.022元/次 或 1500元/月(5000次/天)；拼多多单独计费。支持抖音/拼多多/快手等。
  - 飞书「多平台数据采集助手」插件：零代码，适合不写码场景。
- **关键字段坑**（跨平台必看）：①金额单位——抖音 price 单位是「分」，19900=199元，必须除100；②销量口径——total_sales(累计) vs month_sales(近30天) 是两列，混排会选出吃老本的老品；③拼多多字体反爬、淘宝加密，只有官方/第三方 API 能稳定拿；④价格分售价/促销价/券后价，比价只比同口径(券后价)。
- **热销品选品打法**：按关键词 item_search 建池 → 按 month_sales 降序 → 拆解 Top 款价格带/卖点/SKU 结构。比单看累计销量准。

## 执行要点
- 先确认用户有无京东联盟 appkey/appsecret；无则引导实名注册（这一步 agent 无法代做）。
- 拿到凭据后写自包含脚本：签名函数 + 批量 SKU + 增量写盘 + QPS 限流 + 指数退避。
- 呈现结果必须是「SKU | 标题 | 月销量 | 价格 | 店铺 | 链接」干净表格，不 dump 思考链。
- 做完把脚本落盘到本 skill 的 scripts/ 下。
