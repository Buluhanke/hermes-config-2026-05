---
name: mifi-cpe-capability
description: 5G CPE/随身WiFi 刷机、代理与限速能力判定。Use when 刷CPE/装代理/解限速
version: 1.0.0
author: Hermes Agent
license: MIT
tags: [network, cpe, mifi, 5g, zte, flashing]
metadata:
  hermes:
    tags: [network, cpe, mifi, 5g, zte, flashing]
    related_skills: [clash-mihomo-config, openwrt-router-admin, network-discovery]
---

# 随身WiFi / 5G CPE 刷机与代理能力判定

## When to Use

用户要对随身WiFi / 5G CPE 刷 OpenWrt、装 Clash、开 root、用订阅翻墙、或解除网速限制/去云控时，**先做能力判定再动手**。判定顺序错了会白折腾甚至变砖。

**目标设备锁定（第一铁律）**：用户点名某台设备要翻墙／提速，目标就是那台设备本身。绝不在 Mac 或任何辅助机装 Clash/mihomo 顶替——那是另一个问题的答案，会让整段工作跑偏。若设备本身做不到，先明说做不到，再把「设备当猫 + 上游设备跑代理」作为替代方案单独提出，不要在用户没确认前就实施替代方案。

**限速类问题见 `references/speed-limit-diagnosis.md`**：本地限速开关与远程管理标志都必须实测枚举，不能凭「低价随身 WiFi 一定有云控限速」直接下结论。

## 一、Procedure：先判平台，再判能力

1. **只读识别**：`ioreg -p IOUSB -l -w 0 | grep -iE '"idVendor"|"idProduct"|USB Product Name'` 拿 VID/PID；`ifconfig` 找 USB 网卡（如 en8=192.168.0.148），管理页通常是其网关 192.168.0.1。
2. **读后台真实型号**：`curl -s http://<网关>/index.html`，再取 `js/config/config.js`，读 `DEVICE_MODEL` / `DEVICE` / `PRODUCT_TYPE`。型号名不等于平台：F40 后台 `DEVICE_MODEL` 是 `U25S`、`DEVICE: ufi/u20`。
3. **列能力面**：从 `js/config/<DEVICE>/menu.js` 列可用页面（`#developer_options`、`#vpn_client` 等）；从 `js/service.js` grep 全部 `goformId` / `cmd`，判断有无 USB 调试、AT、telnet、ssh 指令。没有就是没有，别靠猜。
4. **芯片平台定死刷机上限**：
   - 展锐 UMS9620 / T760（F50、U30 Air / MU3350S）：有 mu300-linux，可双系统 OpenWrt + mihomo 透明代理
   - ASR 1903（中兴 F40、U25S / MU3650）：无成熟 OpenWrt 移植，只有去控/改串固件；**不要套 F50 的工具和镜像**
   - 高通 MSM8916（老 410 棒子）：有 OpenWrt/Debian 一键包，另一套工具链
5. **判原厂 VPN**：把页面里所有 `<select>`（含 `offsetWidth=0` 的隐藏项）列出来再下结论——可见面板可能只显示 PPTP/L2TP，隐藏项里还藏着 IKEv1/IKEv2、3DES/AES、DH 组。但无论有几种 VPN，原厂客户端都读不了 Clash 订阅（vless/ss/trojan）；**先确认订阅协议与设备 VPN 协议是否兼容，再动手配置**。
6. **判调试口**：`adb devices` 无设备、`/dev/cu.*` 无串口、8090 网络 AT 关闭、22 关闭 → 无软件 root 通道；只能拆机短接进下载模式。
7. **二选一结论**：平台有 OpenWrt 移植才谈刷机；否则走「设备当猫 + 上游设备跑 Clash」，别假装能在设备上跑代理。
8. **若目标是让 CPE 本身拨 VPN 网关**：先确认网关在该 CPE 支持的协议上公网可达。Nested NAT 的私网 IPv4 + 仅有公网 IPv6 + 设备只支持 PPTP = 无路径（`pppd`/`pptpd` 装得上也白装）。先在网关侧 `ip -4 addr` 和 `ip route get 8.8.8.8` 看是不是私网，再决定要不要装服务端。
9. **若目标是解除网速限制**：按 `references/speed-limit-diagnosis.md` 的顺序——先同路径对比测速 → 枚举本地限速开关 → 查远程管理/云控标志 → 最后才谈去控固件。三项都为空时瓶颈在链路或套餐，不在设备，不要刷机。

## 二、ZTE Web 后台操作（复用已登录 CDP tab，不新建浏览器）

- 在页面上下文里 `require(["service"], function(s){...})` 调 service 方法；登录类方法走 `goform_set_cmd_process`，读状态走 `goform_get_cmd_process?cmd=...&multi_data=1`。
- 登录密码 `WEB_ATTR_IF_SUPPORT_SHA256=2` 时是「SHA256(password) 再拼服务端 LD nonce 做二次 SHA256」；靠页面自己的登录按钮算法，不要手写 hash 直接 POST（缺 AD 参数与 session）。
- **回调先存 `window.__x` 再读，不要用 Promise 包**——callback 不触发时 Promise 永久挂住，脚本只能等超时。
- **登录态是单 tab 的**：`Page.reload` 或另开 tab 会丢 session。登录与后续操作放同一个脚本里连续做完。
- JS 直接改 `input.value` 不触发 Knockout/React 绑定；用 CDP `Input.insertText` + 真实鼠标点击，让页面自己算加密和提交。
- 首次登录跳 `#change_password` 向导（SSID + WiFi 密码 + 登录密码）；**恢复出厂不清除开发者选项密码**。

## 三、Pitfalls

- 「让 X 翻墙」= X 自己当代理客户端，不是让旁边的 Mac / 另一台设备翻墙。用户点名设备后，不要在辅助机上装 Clash/mihomo 顶替——那是另一个问题的答案，会让整段工作跑偏。
- 动手顺序固定：判平台 → 判订阅协议与设备 VPN 协议兼容 → 判网关公网可达 → 最后才装服务端。反过来做会在不可行方案上耗掉大量步骤。
- 不要按商品名判平台，要按后台 `DEVICE_MODEL` + 主芯片丝印判；同名系列可能跨芯片平台。
- `/cgi-bin/luci` 返回 `{"result":"failure"}` 是伪装端点，**不代表真 OpenWrt**，别据此判断可刷。
- 开发者选项有密码保护，但解锁后往往只有频段锁与日志导出，**没有 USB 调试 / AT / root 开关**；解锁成功 ≠ 能刷机。
- 「设备已连接」的页面状态不等于数据通道可用：必须 `curl --interface <USB网卡IP>` 实测出口，再判断是否需要切卡/APN。
- 重置只清配置，不改变平台能力，也不清除开发者选项密码；刷机走不通时重置没有意义。
- 向用户报结论前，把「设备本身能跑什么」和「接它的设备能跑什么」分开说清楚，避免让用户以为设备已翻墙。
- 开发者选项的频段锁是可逆调优项，不是提速捷径：改完必须读回实际工作频段确认生效，无效就恢复原勾选状态，不要把半吊子设置留在设备上。
- 判断「设备被限速」前必须做同路径对照测速（设备 USB 网卡 vs 另一条出口访问同一目标）；只测跨境站得到的慢速是链路瓶颈，不是设备限速。
