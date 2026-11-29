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
9. **若目标是解除网速限制**：按 `references/speed-limit-diagnosis.md` 的顺序——先同路径对比测速 → 枚举本地限速开关 → 查远程管理/云控标志 → 查 WiFi 工作频段（双频硬件默认只开 2.4G 是「同卡手机快、CPE 慢」的常见设备侧原因）→ 最后才谈去控固件。开关全空且频段已最优时瓶颈在链路或套餐，不在设备，不要刷机。

## 二、ZTE Web 后台操作（复用已登录 CDP tab，不新建浏览器）

- 在页面上下文里 `require(["service"], function(s){...})` 调 service 方法；登录类方法走 `goform_set_cmd_process`，读状态走 `goform_get_cmd_process?cmd=...&multi_data=1`。
- 登录密码 `WEB_ATTR_IF_SUPPORT_SHA256=2` 时是「SHA256(password) 再拼服务端 LD nonce 做二次 SHA256」；靠页面自己的登录按钮算法，不要手写 hash 直接 POST（缺 AD 参数与 session）。
- 回调先存 `window.__x` 再读，不要用 Promise 包——callback 不触发时 Promise 永久挂住，脚本只能等超时。
- 在 `Runtime.evaluate` 里读 CGI 用**同步 `XMLHttpRequest`**（`x.open(url,false); x.send(); x.responseText`）。`fetch(...).then(x=>x.text())` 即便带 `awaitPromise` 也常返回 `{}`，会让你误判字段不存在；它消耗了整轮排查才发现值一直就在那里。
- **登录态是单 tab 的**：`Page.reload` 或另开 tab 会丢 session。登录与后续操作放同一个脚本里连续做完。
- JS 直接改 `input.value` 不触发 Knockout/React 绑定；用 CDP `Input.insertText` + 真实鼠标点击，让页面自己算加密和提交。
- 首次登录跳 `#change_password` 向导（SSID + WiFi 密码 + 登录密码）；**恢复出厂不清除开发者选项密码**。

## 四、ZTE F40 网速慢的真实原因与双频同开（2026-11-29 实测）

**用户场景**：同一张 SIM 卡，手机测速 70Mbps，F40 WiFi 只有十几 Mbps → 不是卡限速，是 F40 设备端瓶颈。

**根因**：F40 硬件是双频 WiFi 6（ASR 1903 + 爱科微 8800D40L，2.4G/5G 各 286Mbps，双芯片 `WIFI_DOUBLE_CHIP:true`），但**固件 UI 默认只开 2.4GHz**（`wifi_5g_enable=0`、`WIFI_HAS_5G:false`）。2.4G 拥堵 → 十几 Mbps。

**双频同开开关（关键）**：WiFi 主设置页 `#wifi_main_ssid` 有 4 个 radio（name=wifi_switch）：
- `wifi_switch_all_enable` value=`chip1_2` 标签「2.4GHz和5GHz」—— **隐藏项（offsetWidth=0），但可点，就是双频同开**
- `wifi_switch_24G_disable` value=`chip1`（当前默认）
- `wifi_switch_5G_enable` value=`chip2`
- `wifi_switch_all_disable` value=`0`

**★真正持久化、真重启验证通过的流程（2026-11-29，踩遍所有坑后定稿）**：

关键区分（血泪教训）：
- ❌ `switchWiFiChip` / `setWifiChipSwitchStatus`（ChipEnum=chip1/chip1_2/chip2）：**只改运行时**。返回 success、网页 reload 也保持，但**设备真重启必丢**；且设备重启后处于关态时它也不真生效。别把它当持久化。
- ❌ 直接 `element.click()` 或点容器 `#wifi_switch`：只改 DOM，不更新 Knockout observable，提交读旧值（chip1_2 会变成 chip2 单频）。
- ✅ `WEB_WIFI_PASSWORD_INIT_SET`（`service.setInitPassword()`）：**写 NVRAM，真重启保持**。这是初始化向导接口，带 SSID/SSID_5G/wifi_password/web_password 全套参数。

完整正确步骤：
1. 若设备重启后卡在关态/向导态（SSID=出厂 WIFI6688、radio=0、各接口假 success），先用初始化接口写死账号密码：
   ```js
   require(['service'],function(s){
     s.setInitPassword({SSID:'WIFI6688',web_password:'<密码>',wifi_password:'<密码>',
       AuthMode:'WPA2PSKWPA3PSK',EncrypType:'CCMP',
       ssid_5G:'WIFI6688',wifi_password_5G:'<密码>',AuthMode_5G:'WPA2PSKWPA3PSK',EncrypType_5G:'CCMP',
       wifi_lbd_enable:'0',wifi_syncparas_flag:'0',web_wifi_nfc_switch:'0'},
       function(r){window.__init=JSON.stringify(r)});
   });
   ```
   抓包应见 `goformId=WEB_WIFI_PASSWORD_INIT_SET` + `{"result":"success"}`（密码自动 Base64，传明文即可）。`web_password` 同时成为**登录密码**。
   注意：向导页 viewmodel 的 `saveSSID1()`→`setInitPassword()` 有守卫 `if(getWifiModuleSwitchStatus().WiFiModuleSwitch=='1')` 才提交，否则 `wifi_not_ready`；**直接调 `service.setInitPassword()` 可绕过该守卫**（实测有效）。
2. 写完后 reload，设备退出向导态回正常「主SSID」页。
3. 正常页用**真人点击**（CDP Input 鼠标）：`#wifi_switch_24G_disable`=2.4G / `#wifi_switch_5G_enable`=5G / `#wifi_switch_all_enable`=双频（隐藏项），再点「应用」`#wifi_switch_apply`。此时 `switchWiFiChip&ChipEnum=...` 才生效且 reload 保持。
4. 验证持久化：`service.restart()`（goformId=REBOOT_DEVICE）真重启 → 等设备 IP 回来（约 30-50s）→ 登录页正文应显示 "Wi-Fi 2.4GHz Wi-Fi <SSID>" → 用 web_password 登录 → radio 保持所选值、SSID 正确。

**SwitchOption 陷阱**：`setWifiModuleSwitchStatus` 的 SwitchOption 值 0=关、1=2.4G、2=5G、3=全关（别用3，会把WiFi整个关掉）。它没有双频值。

**★双频同开 + 重启不丢：本机实测结论（2026-11-29，最终）**

用户要求 2.4G+5G 同开且重启不掉。逐接口实测后确认：**固件层做不到**，原因定位清晰：

1. `setAccessPointInfo_chip1_2`（`service.setWifiAccessPointInfoBandSteering`，goformId=`setAccessPointInfo_chip1_2`，`ChipIndex:9`）→ **写 NVRAM，真重启保持**。调用后两颗芯片 AP 都开：`AP[0] chip0 band=b sw=1`、`AP[4] chip1 band=a sw=1`，SSID 都是 WIFI6688。实测重启后这两项仍在。
2. 但**模块总开关 radio（chip1/chip2/chip1_2/0）由 `switchWiFiChip` 控制，返回 success 但重启必回 `0`（WiFi关闭）**。尝试过的持久化手段全部失败：
   - `SET_NV` 写 `wifi_onoff_state=1` → failure（只读变量）
   - `WEB_WIFI_PASSWORD_INIT_SET`（setInitPassword）→ success 但不改 `wifi_onoff_state`
   - `switchWiFiModule` 各 SwitchOption（1/2/chip1/chip2/chip1chip2/3）→ 全 success 但 `wifi_onoff_state` 恒 0
   - `wifi_start_mode`、`wifi_onoff_state` 都是只读状态反映，无写入接口
3. 结论：**AP 配置（SSID/密码/双频开关）能持久，但模块总开关不能持久**。所以每次冷启动后 WiFi 默认是关的，用户必须手动点一次 radio（或用脚本开机后调一次 `switchWiFiChip(chip1_2)`）。

**治本方案**：F40 只当 4G 猫（关闭其 WiFi），双频 WiFi 交给支持持久双频的路由器（用户有 GL-BE6500，OpenClash 那台）。不要让 F40 兼做 AP。

**临时方案（重启后需手动补一次）**：重启后用 `ko.dataFor(#wifi_switch_all_enable)` 设 `wifi_enable('chip1_2')` + 真人点 `#wifi_switch_apply`；双频 AP 配置和 SSID 已持久，只需这一步把模块开起来。

**其他已排除的限速项**`flux_data_volume_limit_switch=0`（流量限额关）、`wifi_speed_control_enable` 空（WiFi限速关）、`router_bw_switch=0`（省电限速，SET 被拒）、`IS_SUPPORT_REMOTE:false`/`HAS_TR069:false`（无云控）。

**频段锁**：开发者选项可锁 NR/LTE 频段（如只锁 n78），但 F40 多数地区/卡只注册 n41/B41，锁 n78 无效（会回落）。默认全频段勾选最佳。

**验证双频是否真广播**：F40 后台字段读不到（wifi_5g_enable 恒 0 不代表状态）；让用户用手机 WiFi 列表看是否出现两个 ZTE_F39B15（或 5GHz 信道）。Mac CoreWLAN 扫描需定位权限，常返回 Code=1，不可靠。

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
