# F50 / MU300 B15 冷启动 FDL 与 B09 降级

## 适用范围

- ZTE F50 / MU300，展锐 UMS9620 / T760 平台，B15 固件；B16 若 `#usb_port` 仍不开 ADB 时按同一入口处理。
- 不是 B09 基线；不是 MTK/U20，也不是 2026 插卡版 `MU5120`。先用后台 `DEVICE` / `DEVICE_MODEL` 确认平台。
- 目的：从 B15 进入 SPD FDL 做只读备份，再降级到 B09；本文件不把全量刷写脚本当安全默认。

## 前置

- macOS、能稳定供电的数据 USB 线、F50 与 Mac 已连接。`usb_port` 页面即使显示 1，也不代表 `adbd` 已启动。
- 工具链：`zte-f50-toolkit` 的 `mac-f50`（`install-mac.sh` 安装 `spd_dump`；`vendor/` 里有 FDL/Ums9620 exploit 资产）。
- 磁盘：lite 备份通常需要十几 GB；另存 `userdata` 还要额外约 20 GB（64 GB 版），先确认可用空间。
- 先确认 F50 当前固件版本；B15 与 B16 的分区表可能不同，写文件前必须以本机 GPT 为准。

## 1. 进入 FDL（必须断电冷启动）

软件重启不进入下载模式：`REBOOT_DEVICE`、`SHUTDOWN_DEVICE`、`adb reboot` 都只回到正常系统。F50 已接 USB 但仍在正常系统时，`spd_dump` 只会打印 `Waiting for boot_diag/cali_diag/dl_diag connection`。

流程：

1. 先启动等候循环（见 `scripts/f50-b15-backup-wait.sh`），让工具阻塞在 FDL 握手。
2. 拔掉连接 Mac 的 USB 线/电源，等待 5 秒；若 F50 另有电源，一并断电。
3. 重新插回 Mac；工具在 60-90 秒内应抓到 FDL。
4. 若工具已超时或没抓到，重新启动等候循环，再次冷启动；不要对一个已在正常系统的设备连续重试写入。

等候循环核心命令（B15 默认 manual；stock 路径会在 FDL2 报 incompatible partition，不要把退出 0 当成功）：

```sh
cd "$TOOLKIT/mac-f50/vendor"
../bin/spd_dump --wait 45 --verbose 1 --kickto 2 \
  exec_addr 0x65012f48 \
  fdl fdl1-dl.bin 0x65000800 \
  fdl fdl2-dl.bin 0xb4fffe00 \
  exec path <OUT> partition_list partition_list.xml r all_lite reset
```

成功标志是 `<OUT>/partition_list.xml` **且** 关键分区齐全；`partition_list` 是独立命令，`r all_lite` 只写分区文件，不会自己生成清单。手动序列要写 `... partition_list partition_list.xml r all_lite reset`，或先单独跑 `partition_list`；退出 0 仍不算成功。`standard` 模式只在确认不触发 FDL2 不兼容时用。

### B15 的 FDL2 兼容陷阱

B15 的 stock `--kickto 2` 路径可能输出 `FDL2: incompatible partition`，随后 `usb_recv failed`，甚至进程退出 0 但没有 `partition_list.xml`。这不是线/权限问题，是 stock FDL2 与 B15 分区表不匹配；不要在没有备份文件时继续写。手动序列用 `exec_addr 0x65012f48` 加载 UMS9620 专用 exec，再按 0x65000800 / 0xb4fffe00 装 fdl1/fdl2，最后 `exec ... partition_list partition_list.xml r all_lite reset`。先只读跑；先生成清单并核对关键分区，写 B09 前仍需完整备份。若手动路径同样失败，停止，不要用全量刷写脚本硬撑。

## 2. 备份

- `r all_lite`：排除非活动槽、blackbox、cache、userdata。`r all` 也排除 userdata/cache/blackbox；**不要以为 `r all` 含用户数据**。
- 备份前先读 GPT：`partition_list partition_list.xml`，检查分区名、偏移、大小和 A/B 成对关系。75 左右分区，`boot_a/b`、`super`、`misc`、`uboot`、`teecfg`、`sml`、`trustos`、`vbmeta*` 都要在清单里。
- 只读备份应覆盖 GPT 两份、SPL 别名、boot/misc/uboot/teecfg/sml/trustos/vbmeta/modem/pm_sys 等；`nr_*`、`prodnv`、`miscdata`、`nv` 类校准/串号分区必须保留本机数据，不能用固件包里的同名 `.bin` 覆盖。
- 若要保 Android 用户数据，单独读 `user_partition`：先用 GPT/`size_part` 拿真实起点与大小，再 `read_part user_partition 0 <bytes> user_partition.bin`；记录 SHA256。不要按“约 20 GB”自己写偏移。
- `r all_lite` 备份核对：生成 `SHA256SUMS`（`find . -maxdepth 1 -type f -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS`）；观察值 45 个文件/4.8G（以 GPT/设备为准），`misc.bin`、`boot_a/b.bin`、`super.bin`、`metadata.bin`、`uboot_a/b.bin`、`teecfg_a/b.bin`、`sml_a/b.bin`、`trustos_a/b.bin`、`vbmeta*_a/b.bin` 必须存在且非零。备份若放在 scratch，24 小时后会被清理，移到 `~/Backups/...`。
- B09 ROM 打包：`zte-f50-b09/` 含 39 个 `.bin`，安全写入 35 个；排除 `splloader.bin`、`miscdata.bin`、`common_rs1_a.bin`、`ztepersist.bin`。`flash-b09-mac.sh` 盲跑会覆盖这 4 个，不要用；改用 `scripts/f50-b09-flash-safe.sh`（35 文件白名单）。`misc` 最后，`set_active a`，再 `reset`。
- `misc` 含 A/B 启动控制与恢复模式控制块；完整备份后再做任何写 `misc` 的操作，恢复时按 CRC/启动记录核对。

## 3. B09 写文件（先验证，后执行）

- B09 ROM 的 `.bin` 放入 `zte-f50-b09/`；`flash-b09-mac.sh` 会写目录里除 `userdata`/cache/blackbox 外的全部 `.bin` 并 `reset`。
- 该设备存在成对写入：向 `boot_a` 写可能同时改动 `boot_b`，A/B 不能按名字单独假设。写完每组都按 GPT 物理偏移读回 A/B 核对；`misc` 最后处理，设置 A 槽 active、B 槽 inactive，核对启动控制 CRC。
- B15 分区表可能与 B16/B09 不同；先对比本机 GPT 再决定是否走全量脚本。18 组/34 分区的顺序只是参考，不是对 B15 的保证。
- 任何 `w`/全量脚本都属于破坏性操作；必须在备份、GPT 核对、A/B 核对完成后才继续。写前保留 A/B boot 与完整 `misc` 备份。
- 若 `spd_dump` 报 `Error writing to serial port`，先冷启动/重连再重试；不要在半写入状态继续跑后续分区。

## 4. 验证

- B09 正常启动后，`adb devices` 应出现 F50 设备（序列号/产品名含 `B09`），`adb shell getprop ro.build.display.id` 含 `B09`，`adb shell id` 仍为 `shell`。
- B09 只是降级基线；root 需要匹配 Magisk/TrustOS 补丁，不能把“B09 能启动”当成已 root。
- 若 B09 后 USB ADB 只短暂出现，先用 `usb_port` 页面重新打开再冷启动/重连；不要以为 `usb_port=1` 在 B15 等价于 ADB。

## 失败时的处理

- 没进入 FDL：确认工具已在等待、设备真断电、USB 线/供电稳定；换线/换端口后再冷启动。
- 备份不完整：不要开始写；补完整 `partition_list.xml`、GPT、boot/misc 后再谈。
- 刷机后不能启动：优先从备份恢复 A/B boot、`misc`、GPT；不要直接用厂商全包覆盖校准/串号分区。