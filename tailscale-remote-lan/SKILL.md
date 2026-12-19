---
name: tailscale-remote-lan
description: "Use when 异地路由器组局域网但不共享翻墙。Tailscale subnet router 配置、批准与验证流程"
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    emoji: "🌐"
    tags: [tailscale, openwrt, subnet-router, site-to-site]
---
# Tailscale 异地组网（subnet router，不共享翻墙）

## When to Use
两台设备处于不同局域网、需要像同一网段一样互访，且明确不要共享任一端出口代理（翻墙）时。

## 适用
两台**异地**路由器（不同公网/不同局域网）要组成局域网互通，但**不共享翻墙出口**。典型：异地小米 OpenWrt + 本地 GL.iNet OpenClash。

## 核心原理（别搞错）
- **subnet router = 只路由指定内网段**，不是全局代理。这才是"组局域网"。
- **exit node = 全局 0.0.0.0/0**，会把对端全部流量导向出口 = 共享翻墙，用户明确不要。
- 关键配置：宣告端 `--advertise-routes=<本端LAN段>`；**接收端用 `--accept-routes=false` + 手动静态路由**只指对端 LAN 段，避免把对端 exit node 的 0.0.0.0/0 学进来导致流量偷跑出口。
- 两端 LAN 网段不能重叠（如都 192.168.8.0/24 会冲突，先改一端）。

## 标准流程
1. 两端装 Tailscale 并登录同一 tailnet。OpenWrt 装法：`opkg update && opkg install kmod-tun tailscale`；官方源无包时用精简版 `wget -qO- https://raw.githubusercontent.com/GuNanOvO/openwrt-tailscale/main/install.sh | sh`（支持 mipsel_24kc/aarch64 等 33 架构，自动按 OpenWrt 版本选 ipk/apk）。CR6608=MT7621/mipsel_24kc，BE6500=aarch64_cortex-a53_neon-vfpv4。
2. 开 IP 转发：`sysctl net.ipv4.ip_forward=1`（OpenWrt 默认已开）。
3. **本地端（有 admin 访问权）**：`tailscale set --advertise-routes=<LAN段> --accept-routes=true`。
4. **异地端**：`tailscale up --advertise-routes=<异地LAN段> --accept-routes=false --snat-subnet-routes=true`，再加静态路由 `ip route replace <对端LAN段> dev tailscale0`（写进 /etc/rc.local 持久，用 `(sleep 15; ip route replace ...) &` 延迟等接口起来）。
5. **必须去 admin 后台批准 subnet route**：https://login.tailscale.com/admin/machines → 找到节点 → 把宣告的路由点 Approve。没批准则路由不生效（AllowedIPs 里看不到该段）。
6. 验证：`tailscale status --json` 里 Peer 的 AllowedIPs 出现对端 LAN 段 = 批准成功；`ping 对端LAN网关IP` 通；对端 LAN 下设备互 ping 通。

## 判断路由是否已批准（分清两个字段）
`tailscale status --json` 里每个 Peer 有两个容易混的字段：
- `PrimaryRoutes` = 这一台**自己宣告**的段（可能还没批准）。
- `AllowedIPs` = 我这台**可以通过它到达**的段（已批准且已接收）。
判据：对端段在 `PrimaryRoutes` 但不在 `AllowedIPs` = 还没批准；两边都没有 = 对端没宣告或我没接受。只看 `100.x/32` 判断路由没意义，那是节点自身地址。

## 诊断已有尾网（能通就别重装）
按顺序查，越早越便宜；每步都用实测，不要凭状态字样下结论：

1. **节点是否真的活**：`tailscale status` 里的 `offline, last seen ...` 只是最近没心跳，别直接当死机。用 `tailscale ping <100.x IP>` 测真实可达（Direct 或 via DERP 都算通）。注意 `tailscale ping` 只认 tailnet 地址（100.x/MagicDNS），直接给 LAN IP 经常超时——那不证明尾网坏。
2. **路由有没有"活广告者"**：本机路由表里能看到 `192.168.x.0/…` 经 `utun*` 的条目（macOS 用 `netstat -rn`），**不等于路径通**。广告者一旦脱机，路由还停在表里但包被黑洞、ping 超时。所以每条要用的段都得对应一个 **Online** 的宣告节点；旧节点继续持有路由会一直误导你。
3. **主机名会撞车**：同一个尾网常有多个同名节点（重装过/留了旧节点），`tailscale status` 只显示主机名。要确认"哪台是我的路由器"，用 **100.x IP 或节点 ID**，不要凭名字匹配——否则会把脱机的旧节点当成在线的。
4. **设备开不开机，先在 LAN 上问**：目标是手机/摄像头/旧盒子时，先从同网段设备直接 ping 它的 LAN IP。不通就是掉电或断网，不是 Tailscale。把"设备关机"和"节点脱机"当两个原因分别查，别合并成一个。
5. **先确认是哪个网段**：一家常同时有多个 LAN（例如本地 192.168.8.0/24 和上游 192.168.0.0/23），设备在哪个段就得走哪段的路由。先看本机实际接口与子网（`ifconfig`、`netstat -rn`），再对目标 IP 判断，不要假设"家里就是一个网段"。
6. **按原因修**：节点在线 + 路由已批准 → 问题在设备/防火墙/网段重叠；在线但段不在 `AllowedIPs` → 去 admin 后台批准；广告者脱机 → 先让广告者在线（重装/重启它的 Tailscale），别在接收端折腾路由。

## 坑
- admin 后台需要对应账号的 Google/Microsoft 登录态；agent 借用的常驻 Chrome profile 往往只有无效 cookie，账号选择页要重新输密码 → 这一步交用户在自己浏览器点，不要猜凭据。
- browser CDP 工具默认连 9222，本机常驻实例在 **9333**；9222 死时用 Python websocket-client 直连 9333 的 /json。
- `tailscale set` 的改动会持久（写状态文件），重启保留。
- exit node 的 0.0.0.0/0 会通过 accept-routes 泄漏到对端 → 不共享翻墙时接收端务必 `accept-routes=false`。
- 浏览器标签用完即关（CDP `/json/close/<id>`），不堆积窗口。
