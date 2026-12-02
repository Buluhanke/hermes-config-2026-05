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
2. **第一次写入前必须整机备份所有分区。** 这类设备是 A/B 双槽（boot0/boot1 + system0/system1），保留原槽就是一秒回滚；分区表删了就只剩售后。备份慢（低速 USB 时可能 0.5-1MB/s），但省不得。
3. **型号/固件版本必须对齐再刷。** 跨型号（X08A ↔ X08C ↔ LX06）或跨大版本写分区直接砖。拿不准就先读出设备当前固件版本，去 Releases 找同版本包。
4. **稳定版固件没有 ADB。** 用户目标若是"装第三方桌面/APP"，必须刷**开发版/测试版**固件；刷稳定版等于白干。开刷前先确认固件包里有没有开放 ADB/开发测试入口。
5. **刷写完成按上游说明收尾**：拔数据线 + 电源，重新上电等 1-2 分钟联网；先验证通道（`adb devices` 或 SSH）再宣布成功。

## 流程

### 1 认型号 → 确定调试口位置
看机身底部标签的**型号**，再对型号表决定要不要拆机（见 `references/model-notes.md`）。带屏音箱类基本都要拆底盖：撕防滑胶垫（取卡针/薄刀片起边）→ 拧下螺丝 → 底盖内小板上的 Micro-USB 调试口。

### 2 接电脑 + 进 BROM
- 数据线必须是**能传文件**的（纯充电两芯线一定失败，这是最高频踩坑）。
- 顺序：先插调试口到电脑 → 拔音箱电源 → 按住音量+（触屏款常要求电源键+音量+同按）→ 插电源 → 电脑枚举到设备后松手。
- 检测（本机实测可用）：`bash scripts/mtk_detect.sh 120`，出现 `✅ 检测到联发科设备` 才算通道打通。手查等价命令：`ioreg -p IOUSB -w0 | grep -A6 '"idVendor" = 3315'`（0x0e8d 十进制 = 3315）。

### 3 装工具链（macOS 可用）
`mtkclient` **不在 PyPI**（`uv pip install mtkclient` 直接报 not found），必须从 GitHub 取源码；`payload_dumper` 用来把官方 payload.bin 拆成分区 img。具体命令与校验见 `references/toolchain.md`。

### 4 备份 → 解包 → 刷写
1. mtkclient 连上后先 `printgpt` 看分区布局，再全量 dump 备份。
2. `payload_dumper.py <payload.bin>` → output/ 下得到各分区 img（有的解出来扩展名要改成 .bin）。
3. 只写目标分区（一般是 system/boot 的 0 号槽），原厂槽原封不动留着当回滚位。
4. 记录写入前后的分区表输出，别只看进度条。

### 5 验证
开机 → 路由器里找设备 IP / `adb devices` → 能进系统设置开开发者选项才算完成。之后装第三方 APP 走 ADB 或厂商的"开发测试"入口。

## 坑

- **外部 DC 口 ≠ 数据口**：只供电。跑到 ioreg 里找不到设备就怀疑"电脑不认"，实际是没拆机接到内部调试口。
- **纯充电线**：表现和口不对一模一样（枚举不出来），换线再试。
- **工具下载**：GitHub 大仓库归档包用 `--max-time` 短超时会留下半截 zip，解压报 `End-of-central-directory signature not found`。改后台长超时或 `git clone --depth 1`，落盘先 `unzip -tq` 验完整性。
- **新版固件可能封 BROM/加签名**：连不上或报认证失败时，先确认设备当前固件版本是否已封堵，而不是无脑重复握手；被封锁的机型只能等社区方案或走拆机 TTL / 编程器路线。
- **刷完不启动**：先怀疑启动槽位（boot_part）指向了没刷的那个槽，切回原槽能立刻救活，别急着以为砖了。

## 支持文件

- `scripts/mtk_detect.sh` — 监听 USB，等 MTK(0x0e8d) 设备出现并给出失败原因排查清单。
- `references/model-notes.md` — 各型号数据口位置、SoC、固件/ADB 现状。
- `references/toolchain.md` — mtkclient / payload_dumper 获取与校验命令。
