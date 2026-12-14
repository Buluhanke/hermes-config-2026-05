---
name: mifi-cpe-capability
description: 5G CPE/随身WiFi 刷机、代理与限速能力判定。Use when 刷CPE/装代理/解限速
version: 1.3.0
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

1. **只读识别 + USB 通道门槛**：`ioreg -p IOUSB -l -w 0 | grep -iE '"idVendor"|"idProduct"|USB Product Name'` 拿 VID/PID；`ifconfig` 找 USB 网卡（如 `en9=192.168.0.159/32`，默认路由经 `192.168.0.1`）。出现 ECM/RNDIS 网卡就说明 USB 数据链路已通，即使 `adb devices` 也可能没有设备——优先用 Web 后台，不要把“没有 ADB”误当“没连上”。若 `ioreg` 只有根设备、没有 `IOUSBHostInterface`，或日志出现 `provider is already opened for exclusive access by pid ...`，先定位并停掉占用该 USB 设备的后台进程（常见是 1688 自动化 Chrome），再重插/重连；用 `log show --last 10m --style compact --predicate 'eventMessage CONTAINS "exclusive access" OR eventMessage CONTAINS "F50"'` 找持有者。用户已确认是数据线时，**不要再建议换线/换端口**，直接查接口枚举与持有者。停掉自动化浏览器要保留 profile 并重开，不要销毁登录态。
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

## F50 / MU300 实战快览（2026-12 核验）

- 设备：ZTE F50 / MU300，展锐 UMS9620 / T760，Android 13，插卡版有 nano-SIM + TF 槽；eSIM 版没有实体卡。F50 Pro / MU3356 是不同固件，mu300-linux 不支持，别套 F50 教程。
- 两种路：① 原厂 Android + UFI-TOOLS 全版（http://192.168.0.1:2333）+ 猫猫 TProxy 插件（mihomo/Clash.Meta，v9.0.0-20261115），做透明代理，不碰分区；② B09 降级 + Magisk Canary 28103 + TrustOS 补丁 + mu300-linux（v2026.12.08.1）OpenWrt 25.12.6 + LuCI，做完整路由器/中继；③ F50 做 5G 上游 + 开Wrt 旅行路由器（如 TR3000）做 Wi-Fi 中继/Clash，最稳。
- **Clash 任务优先**：用户只说“给 F50 装 Clash/翻墙”，先走 route ①（原厂 Android + UFI-TOOLS 2333 + cat TProxy），不先刷 OpenWrt/不必 ADB 冷启动；B09 root/解 BL 也走 route ①。route ② 只在需要完整路由、USB host、硬 WAN/中继时。OpenWrt 是手段，不是“装 Clash”的前提。
- 关键版本/坑：B09 是 root/OpenWrt 稳定基线；B16 常 ~10s 后掉 ADB、verifiedboot 仍绿，需降级 B09；B15 已实测不开 ADB——`#usb_port` 把 `usb_port_switch` 写成 1 后 `adb devices` 仍没有 F50，别重复点该页。B15 需要冷启动进入 FDL 再降级；B13 类似但未实测。B09 降级会清 Android 数据；先备份 GPT/boot/misc/NV（73-75 分区），`r all_lite` 不含 `userdata`，用户数据要单独 `read_part user_partition`；不要用整包覆盖 nr_*/prodnv/miscdata 等校准/串号分区。
- OpenWrt 安装：32GB 用 SD 卡（首次插入），64/128GB 常有尾部空闲；256GB 常 userdata 占满，需切 userdata（风险/会清数据）。写入 boot_b + misc，保留 Android 槽 A；失败 5 次自动回 Android；`mu300-next-boot android` 回切，pin 按 10s 恢复默认/5 次快按进 Android。内核 5.4 更稳；6.18 解锁 USB host/部分功能但早期约 1/20 挂起。
- 代理：mihomo v1.19.32 ARM64（或最新稳定，校验 SHA256）；TUN 用 gvisor，auto-route true，auto-redirect **false**（5.4 内核不支持），MTU 1400，DNS 127.0.0.1:1053，LAN→mihomo 转发；服务 `f50-mihomo`。先 TUN 关测，再开；别照抄 sipa_eth8。
- UFI-TOOLS：/data 留 ~282MiB；高级功能/插件常需 root/特权，失败别硬刷，转 B/C。猫猫 TProxy 端口：HTTP 7890/SOCKS 7891/Mixed 7892/TProxy 7895/DNS 1053/控制 7788；订阅只接受公网 HTTP/HTTPS 无账号密码；Dashboard 7788/ui，secret 自己设。
- 硬件限制：F50 单 Wi-Fi 电台、2.4/5G 只能同时开一个、10 客户端、无网口（USB-C 数据/RNDIS-CDC-ECM；OpenWrt 6.18 + USB 网卡才有 host 模式）。所以“真 Wi-Fi 中继/802.1X”别指望 F50 单独稳定；F50+TR3000 更实用。
- Android 系统 VPN 边界（2026-12-13 核验）：Cloudflare One Agent / Android VpnService 只按应用 UID 收入口径，F50 自己 app 流量进 tun；F50 热点/USB 共享给其他设备是内核 NAT + 另一路由表，不经过 VPN（Google 标热点共享走 VPN Infeasible/Won't Fix）。所以不能说“开了就翻墙”——热点场景用 Clash/mihomo TProxy，验证要测热点下设备的出口 IP。
- 广电卡：APN `cbnet`；F50 5G N1/N5/N8/N28/N41/N78，4G B1/B3/B5/B8/B34/B38，不支持 N79；实名个人流量卡，IoT 卡别拿来刷/代理。

### F50 Web 后台/ADB 现场定位（2026-12 实测）

- PC 版 `http://192.168.0.1/index.html#others` 才有 USB 组：`USB上网协议`（自动/RNDIS/CDC-ECM，只是 USB 网络）、`文件共享`（打开/关闭，USB 开关，常已开）、`网络调试`（4G/5G 频段锁）。手机版 `/m/index.html` 只暴露 `联网设置`（APN）/Wi-Fi/其他（登录密码/更新），不暴露 USB/ADB 页；不要在手机版找。
- Web 后台没有 ADB 开关。B09 root/解 BL 后 `adb devices` 仍可能无 F50：先 `文件共享` 打开（若已开）→ 重启/重插 → 开机立即 `adb devices`（窗口短）；仍不见，查硬件 USB 模式/ADB 开关（USB 口/背面），不要在 Web 后台找或重复刷 B09。
- F50 默认管理密码 `admin`；`MAX_LOGIN_COUNT=5`，先贴纸/默认值再试。登录态单 tab：`Page.reload`/另开 tab 会丢 session，登录和操作放同一个 CDP tab/脚本。PC 版 `#others` 隐藏页/路由以实际 DOM 为准；手机版可能隐藏 USB 页。
- B09 root/解 BL 后不走 FDL 冷启动；FDL 冷启动只给 B15/B16 降级或 OpenWrt 安装。B09 装 Clash 走 route ①/UFI-TOOLS 2333 或 ADB，不要按 B15 冷启动流程重试。

### F50 B15 冷启动 FDL（spd_dump）与备份

B15 的 `#usb_port` 只写 `usb_port_switch=1`，不开 `adbd`；`adb devices` 无 F50。软件 `REBOOT_DEVICE`/`SHUTDOWN_DEVICE` 也不进下载模式。必须**断电冷启动**：F50 已接 USB 但仍在正常系统时，`spd_dump` 只会等 `boot_diag/cali_diag/dl_diag`；拔掉连接 Mac 的 USB 线/电源 5 秒，再插回，工具在 60-90 秒内抓 FDL。若没插够/工具已超时，重新启动等候循环。

等候/备份用 `scripts/f50-b15-backup-wait.sh <zte-f50-toolkit 根目录> [standard|manual]`：工具先等 FDL，再 `partition_list partition_list.xml` + `r all_lite`；lite 不含 `userdata`/cache/blackbox。B15 默认 `manual`：stock 路径会在 FDL2 处报 `FDL2: incompatible partition` 并可能 `usb_recv failed`，进程退出 0 也不等于成功——`r all_lite` 本身不会生成 `partition_list.xml`，必须同一 FDL 会话先跑 `partition_list`，再核对清单和关键分区（`misc`/`boot_a`/`boot_b`/`super`/`metadata`/`uboot`/`teecfg`/`sml`/`trustos`/`vbmeta*`）齐全且非零；缺任何一个都重跑，不要用退出码代替。若出现 `FDL2: incompatible partition`，不要继续写，切到手动 FDL2 序列（见 `references/f50-b15-coldboot.md`）：先 `exec_addr 0x65012f48`，再 `fdl fdl1-dl.bin 0x65000800`、`fdl fdl2-dl.bin 0xb4fffe00`，然后 `exec ... partition_list partition_list.xml r all_lite reset`。该序列是 UMS9620 的 exec_addr 路径；先只读跑，确认清单和关键分区齐全再考虑 B09 写；写前仍必须有完整备份。单分区 `r user_partition ...` 也必须先 `partition_list`：不加载分区表时 FDL2 只读 0x8000（32KB），随后停在 `FDL2 >`，退出码 0 或 0B 文件都不能当成功；读取会话末尾加 `reset`/`poweroff` 退出，不要留交互等待。要保 Android 用户数据，单独 `read_part user_partition` 并记录 SHA256；lite 备份观察值约 45 个文件/4.8G（以 GPT 为准）不含 userdata，scratch 默认 24 小时清理，备份要先移到非 scratch 持久位置。B09 写文件可能同时改 A/B 槽，写前后读回并核对 `misc`/active slot；不要盲目跑全量刷写脚本，`nr_*`/`prodnv`/`miscdata` 等校准/串号分区不得被整包覆盖。

### F50 B09 降级 ROM：下载、白名单与写法

- 固件包：`dikeckaan/zte-f50-toolkit` release `releasev1` 的 `f50-downgrade-unlock-modempatch.zip`（1,022,678,668 bytes；SHA256 `33cfc91eb96f67f49d5b722aaf06c7ccb5ead534f38f896191a72e22c18c1af7`）。GitHub release CDN 会让 `wget -c`/`curl` 在约 923MB 后静止；用 `aria2c -x16 -s16 -k1M --continue=true` 补完，再核 SHA256。不得用未校验的包写分区。
- 解包后 `zte-f50-b09/` 含 39 个 `.bin`；可安全写入的是 35 个 A/B 镜像（`super`、`metadata`、`nr_modem/a-b`、`nr_phy/a-b`、`pm_sys/a-b`、`dtbo/a-b`、`vendor_boot/a-b`、`boot/a-b`、6 组 `vbmeta_*`、`teecfg/a-b`、`sml/a-b`、`trustos/a-b`、`uboot/a-b`、`misc`）。**不得写入** `splloader.bin`、`miscdata.bin`、`common_rs1_a.bin`、`ztepersist.bin`——这些是加载器/校准/串号/持久化数据，B15 备份里已有，整包覆盖会破坏设备。
- 顺序：`super` → `metadata` → 调制解调/电波/电源/DTBO/vendor_boot/boot → 6 组 vbmeta → teecfg/sml/trustos/uboot → `misc` 最后；每组 A/B 都写，`misc` 后 `set_active a` 再 `reset`。A/B 可能成对写入，写完用 GPT 偏移读回核对。`reset` 后 USB 常断开；不要只看 `ioreg` 判断设备没起来，用网页/扫描确认。
- 不要直接跑 `flash-b09-mac.sh`：它会写目录里除 userdata/cache/blackbox 外的全部 `.bin`，会覆盖上述 4 个保护文件。用 `scripts/f50-b09-flash-safe.sh <ROM 目录> --list` 先看白名单，再 `--flash`；脚本内置排除清单，避免整包覆盖。脚本首次执行前仍以备份/GPT/A/B 核对为前提。

## 2026 插卡版边界（2026-12-13 核验）

- “2026 款”只定销售年份，不等于 F50/MU300 代际，更不等于可刷 mu300-linux。实测 2026 插卡版可暴露 `ufi/MU5002` / `DEVICE_MODEL: MU5120`、Web UI 标题“4G Hostless Modem”；这些字符串与 MU300/F50 的 `ufi/MU300` 壳不同，至少不应当把 mu300-linux/UFI-TOOLS F50 教程直接照搬。先读 `js/config/config.js` 的 `DEVICE`/`DEVICE_MODEL`/`PRODUCT_TYPE`，再判硬件/刷机支持。F50 Pro（Wi-Fi 6/X55/16 客户端）也另一台；三者不能用同一教程。
- MU300/F50 平台常见插卡版实测：F50SPV1.0.0B06（有 `usb_port` 页面，易开 ADB）、B08、B09（root/OpenWrt 稳定基线）、B15、B16（常 ~10s 后掉 ADB、需降 B09）。B09 不一定等于“是 2026 批次”；B09 只表示较新的降级基线。
- 2026 插卡版的 SIM 只有一个（单卡单待），TF 槽不是第二卡；TF 槽用于 Linux/存储。若看到“外置双卡槽/双 SIM”，多半是 F50 Pro 或别的型号，先停。
- 存储：32GB 无空闲，Linux 装 TF 卡最稳；64GB 常有约 32GiB 空闲，装内置 Linux 最省心；256GB 常 userdata 占满，需切 ~4GiB 并重建 FS（会清 Android 数据，风险高）。
- **stock 壳不等于可刷**：对 `ufi/MU5002`/`MU5120` 这类 2026 插卡版，Web 后台只露“登录密码/更新管理”，2333/7890/9090 无监听、`adb devices` 无设备；这不构成“不能刷”的最终结论，但**没有 root/ADB/可写口之前不能说能装 Clash**。先确认平台与调试口，再选 UFI/OpenWrt/放弃。
- 装稳定版：用最新 stable release，预发布默认不装（安装器会问要不要装 beta，答 no）；只有特定问题必须旧内核/旧版本时才降级。

## mu300-linux 安装：准备、无人值守与验证

**先实测设备侧前提（别假设）**
- `adb devices` 必须是 `device` 状态。F50 没有屏幕，USB 调试授权框无法点击——授权必须提前存在；看到 `unauthorized` 就是阻塞，不是该重试的问题（换电脑、换密钥都换不掉一个没有授权的无屏设备）。
- 设备必须在 Android；已经装 Linux 就先回 Android（`mu300-next-boot android`，或重置孔快速按 5 次）。
- 主机要 adb、python3、lz4、curl。安装器开跑会先自我更新到 GitHub（有更新就重启自己），离线场景设 `MU300_NO_SELF_UPDATE=1`，否则可能卡在更新环节。

**设备链路探测（插一下就掉时，先分层再动手）**
- 分两层采样，每 1 秒一行，别只看 `adb devices`：系统层 `ioreg -r -c IOUSBHostDevice | grep -c "ZTE\|Unisoc\|MU300"`（0 = Mac 那边一个都没看到），ADB 层 `adb devices` → `device` / `unauthorized` / `offline` / 空。
- 读法：usb 有数、adb 空 = 设备在传输但没有 adbd 接口（USB 配置/模式切换、adbd 没起）→ 不是线问题，去查设备侧 USB 模式与 adbd；两层都 0 = 没插进去、线不带数据或口不供电。
- 记录首次接触时的 `/proc/uptime`。< 60s = 抓到启动窗口（adbd/USB 配置在 boot 完成后才稳），别在这窗口跑备份/安装——下载镜像 + 写盘要十几分钟，窗口一关就一半成功。稳定门槛：连续 60–90 秒 `adb device` 且 uptime 持续增长，再开长任务。
- 排障方向：出现即掉且 uptime 每次重置 = 重启循环（电源/固件），换线/换端口无用；uptime 上升却断链 = USB 运行中断（线/端口/供电），换数据线、给设备自适配器供电、直插 Mac 港、按 关机→插线→开机 顺序重试一次。`adb kill-server && adb start-server` 只治守护进程卡住，不治设备侧。

**顺序**
1. 备份：`tools/backup-device.sh`。它抓 prodnv、调制解调 NV/校验和启动链（含 IMEI）——这些没有通用固件能还原，丢了只会得到一个能开机但调制解调器坏的设备。放到非 scratch 的持久位置（scratch 默认 24h 会被清）。
2. 只读探测：`./install.sh --check`，不写任何东西。看它报的空闲区与分区表：64GB 通常留 ~32GiB，32GB 没有，256GB 常被 userdata 占满；输出像第三种就停，别猜。
3. 无人值守安装：**交互模式下环境变量不会回答问题**（每个问题都直接读 stdin），必须 `--answers FILE`（或 `MU300_NONINTERACTIVE=1`）。answers 模式下每题都要有对应变量，缺一个会以变量名中止，且不假设默认值。默认装预构建镜像（Wi-Fi/BT 固件和调制解调器用户态安装时从你的设备取，不能用别人的）；要自己编译用 `--build`（需要 docker）。
4. 读 summary 再确认：它会列出要写的分区（`boot_b` 或 `boot_a`，再写 misc 里 32 字节；Android 分区不碰）和 boot chain 同步范围。这是唯一会改的地方，除非你走 shrink。
5. 装完**实测**再下结论：`ssh ubuntu@192.168.77.1` 能登（U30 Air 78.1、V50 79.1）、`mu300-device` 识别对的型号、5G 能上网、热点能广播。只看到“安装成功”不算。

**32GB / 256GB 的决策**
- 32GB 无空闲 → 优先 SD 卡（≥700MiB，装好后标签 `mu300sd`，启动时总是优先它）。内置路径要缩 `userdata`：重写分区表并清掉 Android 全部数据，安装器还得让 Android 自己重置一次再接续事务——这条“缩盘→重置→接续”链路没在真机上验证过，默认走卡，只有用户明确要内置且接受全清时才走。
- 256GB 常 userdata 占满 → 同上，风险更高，先问。
- 锁定 bootloader 不阻断安装，但必须 patched TrustOS；没有的话装完会自动回 Android（不是砖）。

**回滚**
- `./uninstall.sh` 移除 Linux。
- Linux 连续启动失败 5 次（可配 1-6）自动回 Android。
- 重置孔按 10s 恢复本次发布的默认设置（密码回默认：OpenWrt root 空、Ubuntu ubuntu/ubuntu），旧设置用 `mu300-reset undo` 找回（文件、装过的包、VPN 设置保留）；快速按 5 次进 Android。

### 坑
- 无屏幕设备不要假设有可点的弹窗或屏幕；交互式授权这类前提先用 `adb devices` 实测状态，不要按“应该有授权”下结论。
- 设备“出现一下就消失”别立刻认定没插好，也别只看 `adb devices`：分两层采样——系统层 `ioreg -r -c IOUSBHostDevice | grep -c "ZTE\|Unisoc\|MU300"`，ADB 层 `adb devices`（device / unauthorized / offline / 空），每 1 秒一行记录。usb 有计数而 adb 空 = 设备在传输但没暴露 adbd（USB 配置/模式变了或 adbd 没起），不是线问题；两层都是 0 = 没插到、线不带数据或口不供电。采样要足够久（至少 60–90 秒）再判：出现即掉且 `/proc/uptime` 每次都回到很小 = 重启循环（电源/固件，换线无用）；uptime 持续上升却断链 = USB 运行中断（线/端口/供电），换数据线、给设备自适配器供电、直插 Mac 港、按 关机→插线→开机 顺序重试一次。
- 安装器开跑会先更新自己并重启进程，你之前改的本地文件或环境可能被覆盖；要定制就在更新之后改，或设 `MU300_NO_SELF_UPDATE=1`。

## 二、ZTE Web 后台操作（复用已登录 CDP tab，不新建浏览器）

- 在页面上下文里 `require(["service"], function(s){...})` 调 service 方法；登录类方法走 `goform_set_cmd_process`，读状态走 `goform_get_cmd_process?cmd=...&multi_data=1`。
- 登录密码 `WEB_ATTR_IF_SUPPORT_SHA256=2` 时是「SHA256(password) 再拼服务端 LD nonce 做二次 SHA256」；靠页面自己的登录按钮算法，不要手写 hash 直接 POST（缺 AD 参数与 session）。
- 回调先存 `window.__x` 再读，不要用 Promise 包——callback 不触发时 Promise 永久挂住，脚本只能等超时。
- 在 `Runtime.evaluate` 里读 CGI 用**同步 `XMLHttpRequest`**（`x.open(url,false); x.send(); x.responseText`）。`fetch(...).then(x=>x.text())` 即便带 `awaitPromise` 也常返回 `{}`，会让你误判字段不存在；它消耗了整轮排查才发现值一直就在那里。
- **登录态是单 tab 的**：`Page.reload` 或另开 tab 会丢 session。登录与后续操作放同一个脚本里连续做完。
- JS 直接改 `input.value` 不触发 Knockout/React 绑定；用 CDP `Input.insertText` + 真实鼠标点击，让页面自己算加密和提交。
- F50 默认管理密码 `admin`；`MAX_LOGIN_COUNT=5`，失败多次可能锁，先看机身贴纸/默认值再试，不要暴力尝试。
- **隐藏页面不等于页面不存在**：手机壳 `/m/index.html` 只渲染部分菜单，`js/config/<DEVICE>/menu.js` 会列出完整 `hash`（如 `#usb_port`、`#network_debug`、`#diagnosis`、`#ota_update`、`#device_setting`、`#router_setting`）。先读菜单配置，再用完整 hash 试；若跳回 `#home`/`#change_password`，说明这个壳没暴露该页，别继续点或伪造。PC 版也可能重定向；以实际加载的 DOM/路由为准。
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
- CPE LAN 与上游路由器常相邻/冲突：F50 可能在 `192.168.0.1`，上游 GL.iNet 在 `192.168.8.1`；看到 LuCI/`GL-BE6500` 页面不等于 F50 后台。先读 `DEVICE_MODEL`/`DEVICE`（F50 2026 插卡版常为 `ufi/MU5002`/`MU5120`、“4G Hostless Modem”）再下结论；不要把上游路由器当 CPE 已重启成功。
- 开发者选项有密码保护，但解锁后往往只有频段锁与日志导出，**没有 USB 调试 / AT / root 开关**；解锁成功 ≠ 能刷机。
- 「设备已连接」的页面状态不等于数据通道可用：必须 `curl --interface <USB网卡IP>` 实测出口，再判断是否需要切卡/APN。
- 重置只清配置，不改变平台能力，也不清除开发者选项密码；刷机走不通时重置没有意义。
- 向用户报结论前，把「设备本身能跑什么」和「接它的设备能跑什么」分开说清楚，避免让用户以为设备已翻墙。
- 后台 `0 台无线设备` / `0bps` 只表示没 Wi-Fi 客户端/流量统计未更新；USB ECM 网卡已通也要能进管理页。先 `ping`/`curl` 网关、`ifconfig` 网卡，再谈设备故障。
- 开发者选项的频段锁是可逆调优项，不是提速捷径：改完必须读回实际工作频段确认生效，无效就恢复原勾选状态，不要把半吊子设置留在设备上。
- 判断「设备被限速」前必须做同路径对照测速（设备 USB 网卡 vs 另一条出口访问同一目标）；只测跨境站得到的慢速是链路瓶颈，不是设备限速。
- 无屏设备的操作指令必须落在真实控制面上：F50 没有屏幕，“点允许”“点应用”这类指令不可能执行——该写的是重置孔按法、Web 后台、物理按钮，或明确“这步需要你在设备上操作”。先确认控制面，再写步骤；别按有屏手机的流程交代。
