# 型号速查：数据口 / 固件 / ADB 现状

判断顺序：先看机身底部标签的**型号**，再决定是否需要拆机。型号不对，后面全白做。

| 型号 | 产品 | SoC | 数据口位置 | 备注 |
|---|---|---|---|---|
| X08A | 小米小爱触屏音箱 Pro 8（8 寸屏，1280×800） | MT8167A + 1G/8G，Android 9 | **拆机**：撕底部防滑胶垫 → 拧螺丝 → 底盖内小板上的 Micro-USB | 外壳 DC 12V 圆口仅供电 |
| X08C / X08E | Redmi 触屏音箱 8 系 | MTK | 同上（底盖内） | 常与 X08A 混称，固件**不通用** |
| OH2P | Xiaomi 智能音箱 Pro（新款圆柱） | Amlogic A113X | 底部**外露 Type-C**，不用拆 | 走 Amlogic Flash Tool / update.exe，不是 mtkclient |
| LX06 | 小爱音箱 Pro（旧款黑色带红外） | Amlogic A113X | 拆机后主板上的 Micro-USB | 社区补丁最成熟（open-xiaoai） |
| L06A | 小米 Sound 高保真音箱 | Amlogic A113X | 拆机后主板 Micro-USB | 同上 |

## SoC 决定工具链，别搞错

- **MTK（MT8167A 等）** → `mtkclient` / SP Flash Tool，BROM 模式，VID 0x0e8d。
- **Amlogic（A113X 等）** → Amlogic Flash Tool + `update.exe identify / bulkcmd / partition system0 <img>`；分区是 boot0/boot1 + system0/system1 + data 的 NAND 双槽，固件是 squashfs。

## 固件与 ADB 现实

- 官方**稳定版固件不给 ADB、不给开发者选项**；要装第三方 APP/桌面，必须刷开发版或测试版固件。
- 拿不准版本：先在设备设置里看当前固件号，或抓 OTA 接口 / 用社区固件查询站取同版本包。跨大版本直接写分区风险高。
- Amlogic 系有社区补丁固件（开 SSH、关 OTA），默认密码通常是 `open-xiaoai` 一类公开值；**优先用与设备当前版本号一致的包**。
- 小米固件 CDN 形如 `https://cdn.cnbj1.fds.api.mi-img.com/xiaoqiang/rom/<型号>/payload_<版本>_<哈希>.bin`，哈希随版本变，必须从 OTA 接口或社区帖拿到完整链接，不能猜。

## X08A 镜像内部结构（实测）

型号表里 X08A 是最常遇到的一台，结构记在这里可省一整轮 dump→debugfs 摸索：

- 身份：`ro.product.model=X08A`、`ro.product.name=mi_x08a`、`ro.build.version.sdk=28`（Android 9）、分辨率 1280×800。
- 存储：eMMC `8GTF4R`，用户区约 8 GB（`0x1d200000`）。
- GPT：`proinfo / nvram / persist / seccfg / lk_a,b / boot_a,b(16MB) / para / logo / dtbo_a,b / expdb / frp / tee_a,b / kb / dkb / metadata / system_a,b(各2GB) / vendor_a,b(各512MB) / userdata(约2.1GB) / flashinfo`。**没有独立 vbmeta 分区**。
- `/system` 是 ext4，标准 AOSP 布局（`/system /vendor /product /odm /init /init.rc`），`/system` 根上有 `verity_key`。
- ADB 现状（system 层，**不是生效层**）：`/system/bin/adbd` 在（1.2MB）、`init.usb.configfs.rc` 保留了 `start adbd` 规则，但 `/system/etc/init/` 里**没有 `adbd.rc`**、`init.rc` 里只有 ueventd/console/flash_recovery 三个 service，`/system/etc/prop.default` 是 `ro.secure=1 / ro.adb.secure=1 / ro.debuggable=0`。
- **ADB 真开关在 `boot_a/b` 的 ramdisk 里**（各 16MB，gzip+cpio newc）：ramdisk 内自带一份 9.7KB 的 `prop.default`（`ro.secure=1 / ro.adb.secure=1 / ro.debuggable=0`，且 `persist.sys.usb.config` 同时有 `none` 和 `mtp` 两行）与 `init.rc`，后者已有 `service adbd /sbin/adbd`（不是 `/system/bin/adbd`）和 `on property:ro.debuggable=1 → start adbd`。**改 system 那份 prop 无效**，解包方法见 `boot-image-ramdisk.md`。
- boot ramdisk 兼带 recovery 角色（`--device_banner=recovery`、`service recovery`、只有带 `recoveryonly` 的 `recovery.fstab`）属正常，不是刷错镜像。
- boot_a 与 boot_b 的 cmdline 完全相同、都不含 `slot_suffix`；`para`(512KB) 与 `metadata`(35MB) 实测全零，`lk_a/b` 里有 `current-slot` / `slot-successful:_a/_b` 字符串。**槽位状态至今未证实**：只刷 `system_a` 时开机毫无变化（当时推断跑的是 `system_b`），但把 `system_b` 也刷成同一改造版后，开机依旧原厂、预装全部可用且能正常打开——所以"跑的是另一个槽"这个推断不成立，运行中的系统不在 GPT 的 `system_a/b` 上（或被某种机制还原）。**这台设备上"改 system 分区"这条路未经证实可行**，不要按已验证流程对待，更不要再去写第三轮 2 GB 赌一次。
- `ro.boot.selinux=disable` —— SELinux 没开，改 system 不用处理策略。
- 预装规模：`/system/app` 约 30 个、`/system/priv-app` 约 30 个。可删的代表：优酷/腾讯视频/爱奇艺 SDK/快应用/小爱商店/语音助手/语音唤醒/视频通话/儿童生态/反馈/屏保/OTA 客户端/百度定位。必留的代表：`MiSystemUI`、`PackageInstaller`、`MicoSettings`、`MtkDocumentsUI`、`MtkMediaProvider`、`MtkBluetooth`、`MiSmartHome`、`MeshGateway`、`MicoAccount`、`MicoLauncher`、`MicoFallbackHome`、`EngineerMode`、`webview`。
- OTA 脚本不在 system 分区，在 vendor。

## 刷完能做什么

ADB 通了之后才是改造阶段：装第三方桌面（如触屏音箱的 HomeView 类）、换启动器、装 HA/媒体客户端。带屏机型存储普遍只有 8G、内存 1G，装大 APP 前先看剩余空间；**能放到局域网服务端算的一律别塞进音箱**（这台机器只适合当"耳朵、嘴、屏幕"）。

**选 APP 两个硬卡，缺一个就白装**：

1. 先验 `armeabi-v7a` 资产 —— 这类机型是 32 位 ARMv7，现代 APK 多数只发 `arm64-v8a`，装上直接 `INSTALL_FAILED_NO_MATCHING_ABIS`。
2. Manifest 里没锁 `screenOrientation` 的才适合横屏机型（二进制 AXML 里 grep 不到 `orientation`/`portrait`/`landscape` 即未锁），锁竖屏的在 1280×800 上很难用。

**免登录免会员听歌**用 `maotoumao/MusicFree`：插件化播放器，本体不含任何音源，Releases 取 `app-armeabi-v7a-release.apk`，音源靠社区订阅源（社区维护的 `musicfree-plugins` 仓库，订阅地址形如 `.../sub/padao/main.json`）。项目自带的示例插件仓库已因告知函移除国内厂商源，得用社区订阅。对比：`XiaoMusic` 那类「轮询小米云端对话记录做口令」的方案依赖原厂服务在线，与「删掉小爱、精简系统」的路线正面冲突，不要往这条路上带。

**这位用户在这类设备上的默认口径**（动镜像前按它列删/留清单过目）：

- **影视类零容忍**：视频 APP、优酷/腾讯视频/爱奇艺 SDK/快应用/待机屏保推内容全部删掉，之后也不再装——只留相册组件（桌面/壁纸要用）。
- **音乐要免费、免登录、免会员**（上面 MusicFree 那条）。
- **系统除骨架和米家全清**，但 `EngineerMode`（救砖入口）、`MicoFallbackHome`（换桌面失败兜底）、输入法、文件管理、蓝牙/媒体 provider 必须留。
- **语音层默认走「设备端直接可用的 AI APP」**（豆包 / Kimi / 通义 这类自带语音对话、走公网、模型由厂商自己更新的 APP），并在刷完后逐个实测流畅度再定留哪个（1G 内存跑 AI APP 的关键是别卡，不是功能多）。
- **不要把「让家里常开机器上的 Agent 当大脑」当默认方案推**。用户对这条路有过明确否决，两条理由都成立且是结构性障碍：① 那种架构绑死某个模型/服务，模型一失效整套语音就哑——这位用户的铁律本来就是「不绑定任何模型」；② 设备通常不跟那台常开机器在同一局域网，而这类桥接（WebSocket 音频流）天生要求同网段或额外一层穿透。要提必须先确认这两条前置都满足（同局域网，或已用 Tailscale 之类打通），并且不要同时押上一个会过期的模型。
