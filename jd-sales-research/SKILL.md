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

## 执行要点
- 先确认用户有无京东联盟 appkey/appsecret；无则引导实名注册（这一步 agent 无法代做）。
- 拿到凭据后写自包含脚本：签名函数 + 批量 SKU + 增量写盘 + QPS 限流 + 指数退避。
- 呈现结果必须是「SKU | 标题 | 月销量 | 价格 | 店铺 | 链接」干净表格，不 dump 思考链。
- 做完把脚本落盘到本 skill 的 scripts/ 下。
