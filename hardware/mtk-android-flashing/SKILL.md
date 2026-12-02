---
name: mtk-android-flashing
description: MTK安卓设备线刷 mtkclient BROM 分区备份。Use when 刷MTK安卓音箱/平板/盒子
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [mtk, android, flashing, brom, xiaomi, hardware]
    category: hardware
triggers:
  - 刷机
  - 线刷
  - 音箱刷机
  - mtkclient
  - BROM
  - payload.bin
  - 变砖
  - 小爱音箱刷机
---

# MTK 安卓设备线刷（BROM / mtkclient）

适用：小爱音箱、触屏音箱、平板、电视盒子等联发科 SoC 设备。刷写通道是 SoC 的 **BROM 模式（USB VID 0x0e8d）**，跟系统里的 ADB 无关 —— 系统进不去、变砖了也照样能刷，前提是 BROM 没被新固件锁死。

## When to Use

- 用户说"音箱/平板/盒子刷机"、"线刷"、"拆机刷固件"、"变砖救活"，且设备是**联发科 SoC**（小爱触屏音箱 X08A/X08C、红米触屏音箱、MTK 平板等）。
- 用户把设备插上电脑但系统里看不到它，需要判断是接口/线/模式问题还是固件封堵。
- 需要装第三方 APP/桌面到官方封闭系统（先刷开发版固件换 ADB 权限）。
- **不适用**：Amlogic 系机型（OH2P / LX06 / L06A）走 Amlogic Flash Tool，见 `references/model-notes.md` 与 `references/toolchain.md` 末尾；纯 ADB 日常控制/投屏走 `android-control`。

## 铁律

1. **先证明电脑看得见设备，再谈刷机。** 外壳上外露的 DC 圆口只有供电（无 D+/D-），插上电脑不出现任何 USB 设备属正常。ioreg 里查不到 MTK 设备 = 调试口 / 数据线 / BROM 模式三者之一不对，绝不在"看不见设备"的状态下开始下一步。
2. **第一次写入前必须整机备份所有分区。** 这类设备是 A/B 双槽（boot0/boot1 + system0/system1），保留原槽就是一秒回滚；分区表删了就只剩售后。备份慢（低速 USB 时可能 0.5-1MB/s），但省不得。备份目录要当场产出两样附属物，否则半年后没人会用：`shasum -a 256 *.bin > SHA256SUMS.txt`，以及一份 `README.md` 恢复说明书（分区表、每块内容、`mtk w <分区> <文件>` 命令、哪些小块如 persist/proinfo/nvram 丢了售后也救不回）。
3. **型号/固件版本必须对齐再刷。** 跨型号（X08A ↔ X08C ↔ LX06）或跨大版本写分区直接砖。拿不准就先读出设备当前固件版本，去 Releases 找同版本包。
4. **稳定版出厂不开 ADB —— 但不必为此去刷开发版。** 小米的做法通常是把 `adbd` 的 service 定义从 init 里摘掉、并把 `prop.default` 的 `ro.secure/ro.adb.secure/ro.debuggable` 全置安全值，**二进制本身还在**。手上有 BROM 全权限时，改本机 `system` 镜像恢复 ADB 比刷来路不明的开发版包更可控，也不受型号混淆（X08A↔X08C）之害。配方见 `references/system-image-surgery.md`。
5. **动手前把两件影响用户决策的事先讲清楚**：① 这类 A/B 双槽机型上 OTA 会把官方新版写进你没刷的那一槽再切启动槽，用户看到的现象是"我的改动自己消失了"——必须主动说明怎么堵（三条通道见 `references/system-image-surgery.md`）；② 只刷 `system_a`、原厂 `system_b` 一个字节不碰，就等于"干净版日常 + 原厂版备用"随时切换。不讲这两点，用户会被迫在"干净"和"原厂功能还能用"之间二选一，而硬件本来不必二选一。
6. **刷写完成按上游说明收尾**：拔数据线 + 电源，重新上电等 1-2 分钟联网；先验证通道（`adb devices` 或 SSH）再宣布成功。
7. **长任务每轮都报「百分比 + 速度 + 剩余分钟」，别只说"在跑"。** 备份 30 分钟、低速写入 45 分钟这种量级，用户会反复问"完成多少了/可以了吗"。每次答复直接从日志里抠 `Write: (0x…/0x…), … MB/s … left` 那一行 + 换算成已写/总量，并给一张剩余时间节奏表；同时明确重复"不断电不拔线"。设备没出现时也要说清当前是 `count=0` 还是已在等待，别用"应该快了"糊过去。

## 流程

### 1 认型号 → 确定调试口位置
看机身底部标签的**型号**，再对型号表决定要不要拆机（见 `references/model-notes.md`）。带屏音箱类基本都要拆底盖：撕防滑胶垫（取卡针/薄刀片起边）→ 拧下螺丝 → 底盖内小板上的 Micro-USB 调试口。

### 2 接电脑 + 进 BROM
- 数据线必须是**能传文件**的（纯充电两芯线一定失败，这是最高频踩坑）。
- 顺序：先插调试口到电脑 → 拔音箱电源 → 按住音量+（触屏款常要求电源键+音量+同按）→ 插电源 → 电脑枚举到设备后松手。
- 检测（本机实测可用）：`bash scripts/mtk_detect.sh 120`，出现 `✅ 检测到联发科设备` 才算通道打通。手查等价命令：`ioreg -p IOUSB -w0 | grep -A6 '"idVendor" = 3315'`（0x0e8d 十进制 = 3315）。

### 3 装工具链（macOS 可用，调用时必须 sudo）
`mtkclient` **不在 PyPI**（`uv pip install mtkclient` 直接报 not found），必须从 GitHub 取源码；`payload_dumper` 用来把官方 payload.bin 拆成分区 img。具体命令与校验见 `references/toolchain.md`。

装好后封装成一行 wrapper 免每次 activate，并且**一律用 `sudo` 调**（原因见「坑」首条）：

```bash
# ~/.hermes/tools/mtk
exec "$HOME/.hermes/tools/mtk-venv/bin/python" "$HOME/.hermes/tools/mtkclient/mtk.py" "$@"
# 调用： sudo ~/.hermes/tools/mtk printgpt
```

### 4 备份 → 解包 → 刷写
1. mtkclient 连上后先 `printgpt` 看分区布局，再全量 dump 备份（`rl <目录>`）。
2. `payload_dumper.py <payload.bin>` → output/ 下得到各分区 img（有的解出来扩展名要改成 .bin）。
3. 只写目标分区（一般是 system/boot 的 0 号槽），原厂槽原封不动留着当回滚位。
4. 记录写入前后的分区表输出，别只看进度条。

**速度实测**：stage2 提速成功后稳定 3.8~4.0 MB/s，7.3GB 全盘备份约 30~35 分钟；低速模式（0.5~1MB/s）则是数小时。备份/写入期间数据线与电源都不能动。加 `--noreconnect` 的写入实测 0.81 MB/s 全程无掉线，2GB 约 45 分钟——写分区优先稳，别为了快把 45 分钟变成第三遍重来。

**改造优于找固件**：手上有 BROM 全权限时，不必去等社区开发版包（型号不匹配直接白屏），直接改本机 `system_a` 镜像再刷回：

1. 用 `debugfs` 读镜像查硬事实：`prop.default` 的 ADB 开关、`/system/etc/init/` 里有没有 `adbd.rc`、`/system/bin/adbd` 在不在、`ro.boot.selinux` 值。
2. **永远改副本**：`cp system_a.bin system_a_patched.bin`，dump 出来的原镜像留档不动。
3. 开 ADB 三件套：改 `prop.default` 三个开关 + 新建 `adbd.rc` service 定义 + 置 `persist.sys.usb.config=mtp,adb`。**只改 prop 不补 service 定义无效**（见「坑」）。
4. 删预装、关 OTA（三条拦截点见参考文件）。
5. 写回 `system_a` 后先验证 ADB 通了，再谈装 APP。

完整命令与配方：`references/system-image-surgery.md`。

### 5 验证
开机 → 路由器里找设备 IP / `adb devices` → 能进系统设置开开发者选项才算完成。之后装第三方 APP 走 ADB 或厂商的"开发测试"入口。

## 坑

- **外部 DC 口 ≠ 数据口**：只供电。跑到 ioreg 里找不到设备就怀疑"电脑不认"，实际是没拆机接到内部调试口。
- **纯充电线**：表现和口不对一模一样（枚举不出来），换线再试。
- **macOS 不加 sudo 一定失败（实测）**：握手能走到 `BROM mode detected` + `Exploitation - Kamakiri Run`，随即报 `USB CORE ERROR` / `[Errno 13] Access denied (insufficient permissions)` / `Error on sending payload`。这不是设备问题也不是 exploit 不支持，纯粹是 libusb 需要 root。看到 Errno 13 直接加 `sudo` 重跑，不要折腾驱动。
- **写入/重连阶段报 `USBError(5, 'Input/Output Error')` + `struct.error: unpack requires a buffer of 12 bytes`（栈在 `reinit()` → `get_ram_info()`）→ 加 `--noreconnect`**。这是老 SoC（MT8167 一代）不支持 stage2 高速重连，握手成功、DA 也上传了，卡在提速那一步把 USB 顶掉。加参数后全程稳定不掉线，代价是速度从 3.9 MB/s 掉到约 0.8 MB/s：**备份 7.3GB≈35 分钟（高速）vs 写 2GB≈45 分钟（noreconnect）**。宁可慢，不要在写分区时赌重连。
- **启动时设备已掉线 → mtk 不进入等待模式，直接 USBError 退出**。判断方法：日志里有 `Waiting for PreLoader VCOM` 和连续 `.....` 才是真在等；一上来就抛栈说明抓的是失效句柄。此时先 `ioreg -p IOUSB -w0 | grep -c MT65xx` 复核为 0、确认无残留 `mtk.py` 进程，再重开进程，看到等待横幅之后才让用户拔插。
- **`mtk.py` 无设备时会一直挂着不退**：前台跑就等满超时，属正常轮询行为。要让它"等设备出现"就 `background=true` + notify，然后让用户拔插电源；别用 `timeout`（macOS 没有该命令）。
- **固定时长的检测脚本会报假阴性**：`mtk_detect.sh 120` 这类窗口常常在用户还没插好电源时就到期，脚本打印"没检测到"，而设备其实在脚本结束前一瞬才枚举出来——别据此判"口/线不对"，先 `ioreg -p IOUSB -w0 | grep -c MT65xx` 复核一次，或让用户确认插好后再跑一轮。真实枚举名可能是 `MT65xx Preloader`（VCOM），窗口只有几秒。
- **工具下载**：GitHub 大仓库归档包（mtkclient 约 31MB）用 `--max-time` 短超时会留下半截 zip，解压报 `End-of-central-directory signature not found`。后台长超时重下，落盘先 `unzip -tq` 验完整性。`ghproxy.net` / `hub.gitmirror.com` 镜像可用但慢，codeload 直连后台跑更稳。依赖装清华镜像并跳过 `pyside6`（CLI 用不到 GUI）。
- **`persist.sys.usb.config` 的原值往往是 `none`（实测 X08A）**：意思是 USB 口彻底关闭、只供电——这就是"插上电脑什么都不出现"的系统层原因，比没接对调试口更隐蔽。改 prop 时要把它改成 `mtp,adb`；另外 persist 属性有 `/data/property/<key>` 持久化文件时 `prop.default` 的默认值不生效，所以要在 `adbd.rc` 的 `on boot` 里先 `rm /data/property/persist.sys.usb.config` 再 `setprop`。
- **`adbd` 二进制在 ≠ ADB 能用**：`init.usb.configfs.rc` 里往往还留着 `on property:sys.usb.config=adb … start adbd`，但 `/system/etc/init/` 下没有 `adbd.rc`、`init.rc` 里也没有 `service adbd`，于是 `start adbd` 找不到服务直接静默失败——改 prop 开到 `ro.debuggable=1` 依然连不上。判断顺序：先确认 `service adbd` 定义存在，再谈 prop。
- **删预装别碰 `/system/priv-app` 的骨架**：`PackageInstaller` / `MiSystemUI`(SystemUI) / 设置 / `StorageManager` / `ManagedProvisioning` / `DefaultContainerService` 删掉就是黑屏或装不了 APP。可删的集中在 `/system/app`（视频、商店、快应用、语音助手、屏保、反馈上报这类用户级预装）。
- **改 system 前先确认有没有 verity**：镜像根目录出现 `verity_key` 时，要检查 `/vendor/etc/fstab*` 里 system 条目有没有 `verify` 选项；fstab 在 **vendor 分区**而不是 system 里，system 里的 `/vendor` 只是空挂载点——只 dump 了 system 就去查 fstab 会查空。**fstab 写了 `verify=` 不等于 verity 真启用**：决定性判据是看 `metadata` 分区（`verify=` 指向的那块）——全 `0x00` 说明 hashtree 根本没生成、正常启动不校验，可以放心改 system；有大量非零数据才要担心。boot 的 cmdline 里出现 `veritykeyid=id:...` 只代表预留了 key，不代表强制。
- **给这类设备挑 APP 先验 `armeabi-v7a`**：X08A 一代是 32 位 ARMv7，现代 APK 多数只发 `arm64-v8a`，装上直接 `INSTALL_FAILED_NO_MATCHING_ABIS`。看 Releases 资产名里有没有 `-v7a` / `armeabi-v7a` 再推荐，别按 star 排名直接下；顺带看 Manifest 有没有锁 `screenOrientation`（横屏机型上锁竖屏的 APP 体验很差，二进制 XML 里 grep 不到 orientation 字段即未锁）。
- **新版固件可能封 BROM/加签名**：连不上或报认证失败时，先确认设备当前固件版本是否已封堵，而不是无脑重复握手；被封锁的机型只能等社区方案或走拆机 TTL / 编程器路线。
- **改完 system 被系统自己回滚（症状：开机后改动"消失"）**：AOSP 的 `update_verifier`（`/system/etc/init/update_verifier.rc`）开机校验当前槽，发现被改就标记失败、回滚到另一槽；`update_engine.rc` 里的 `on property:ro.boot.slot_suffix=* → enable update_engine` 是每次开机无条件启用 OTA 引擎。改 system 镜像时这两个 rc 必须删，只删厂商的 OTA 客户端 APP（如 MicoRomUpdate）不够。
- **刷完不启动**：先怀疑启动槽位（boot_part）指向了没刷的那个槽，切回原槽能立刻救活，别急着以为砖了。
- **`--offset` / `--length` 按十六进制字节解析**（源码 `int(self.args.length, 16)`）：`--length 20` 是 0x20 = **32 字节**，不是 20 MB。要读 4 KB 写 `--length 1000`，读 20 MB 写 `--length 1400000`。给错会只读几十字节，还误以为校验失败。
- **精确回读验证法（不用读整个分区）**：本地 `debugfs -R "stat /system/etc/prop.default" img` 拿到 `EXTENTS: (0):<块号>`，字节偏移 = 块号 × 4096；然后 `mtk r system_a out.bin --offset <十六进制偏移> --length 1000` 只读 4 KB 就能判断设备上那个文件是新版还是旧版。2 GB 分区全读要 41 分钟，这个方法几秒出结果。
- **A/B 设备改完不生效 ≠ 写入失败**：刷完 `system_a` 开机一切照旧（预装都还在、ADB 连不上）时，先用上面的精确回读证明目标槽内容确实变了；变了就是设备从**另一个槽**启动（实测 X08A 真正跑的是 `system_b`），把同一镜像刷进活跃槽即可。不要盲目重刷同一个槽，也不要怀疑写入。
- **`para` / `metadata` 全零不代表查不到槽**：MTK 设备槽信息可能由 preloader/lk 自持（`strings lk_a.bin | grep -i slot` 能看到 `current-slot`、`slot-successful:_a/_b`、`slot-retry-count:_a/_b`）。找不到可写的槽记录时，直接刷活跃槽比找槽点更省时间。boot 的 cmdline 里没有 `slot_suffix` 也不能排除 A/B 运行。

## 支持文件

- `scripts/mtk_detect.sh` — 监听 USB，等 MTK(0x0e8d) 设备出现并给出失败原因排查清单。
- `scripts/debugfs_rmrf.py` — debugfs 递归删目录 / 改文件后修权限（`sif`），补 debugfs 没有 `rm -r` 的缺口。
- `references/system-image-surgery.md` — dump 出来的镜像怎么改：macOS 上 `debugfs` 读写 ext4、恢复 ADB 三件套、删预装、关 OTA。
- `references/model-notes.md` — 各型号数据口位置、SoC、固件/ADB 现状、X08A 镜像内部分区与预装清单。
- `references/toolchain.md` — mtkclient / payload_dumper 获取与校验命令。
