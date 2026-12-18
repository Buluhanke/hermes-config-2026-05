# Android 设备变慢/卡顿排障（adb，非 root 优先）

适用：安卓手机/平板（含华为 EMUI、平板）突然变卡、App 转圈、系统 UI 掉漂。目标是区分"存储/缓存/后台/App 问题/系统分区"，只做可逆操作，进行中的任务不打断。

## 取证顺序（按这个来，不要一上来重启/清数据）

```bash
ADB=/Users/aimac/.local/bin/adb; D=<设备>
$ADB -s $D shell getprop ro.product.model; $ADB -s $D shell getprop ro.build.version.release
# 1) 内存/交换（判据核心）
$ADB -s $D shell grep -E 'MemTotal|MemFree|MemAvailable|SwapFree' /proc/meminfo
# zram/swap 容量与使用见 `dumpsys meminfo` 的 ZRAM 总量与 swap 行（无需直接读 /sys）
$ADB -s $D shell dumpsys meminfo | grep -iE 'swap|zram|avail'     # 实际 swap 使用
# 2) 谁占内存
$ADB -s $D shell ps -A -o RSS,NAME --sort=-RSS | head -20
# 3) 是否被 LMK 杀（系统组件被杀 = 内存压力）
$ADB -s $D shell logcat -d -b events | grep -E 'am_kill|lmkd' | tail -20
# 4) 前台在什么（决定能不能停某个 App）
$ADB -s $D shell dumpsys activity activities | grep -E 'mResumedActivity|topResumedActivity'
# 5) 存储/分区（注意只读系统分区）
$ADB -s $D shell df -h
$ADB -s $D shell mount | grep -E 'erofs|/data'
# 6) 电量/健康（不是卡顿主因，先排除）
$ADB -s $D shell dumpsys battery | grep -E 'level:|status:|health:'
```

## 判据（别被误导）

- **内存/交换压力**：`MemAvailable` 低（几百 MB 量级）+ `SwapFree` 接近 0 + `am_kill ... LowMem` 频繁 → 这是"内存/交换"问题，不是存储。
- **`df` 里 `/` 或 `/system` 显示 100%**：华为/安卓常把只读 `erofs` 系统镜像挂在 `/`，`df` 按镜像大小报满属正常；**不要据此"系统盘满"**。真正看 `/data`（可写）和 `df -h /data`。
- **zram 满**：`SwapFree` ~0 但 zram 仍挂，说明压缩交换用尽；此时再吃内存就会直接 LMK。根治是降内存占用或重启（重启重建 zram），不是"加 swap"（无 root 通常做不到）。
- **高 RSS 且前台就是它**：不要 `am force-stop`；让用户在 App 内收尾/关页面。若它在后台且不重要，可考虑 app sleep/省电，但系统组件（system_server/systemui/HW 服务）别禁。
- **LMK 杀 settings/permissioncontroller/thememanager**：是内存压力的症状，不是这些 App 坏；先降内存占用或重启。
- **存储 85% 以上**：会拖慢写入/安装，但通常不是"卡"的主因；先看内存。

## 安全动作（按序，先可逆）

1. **动画降档**（感官提速，立刻可逆）：
   ```bash
   $ADB -s $D shell settings put global window_animation_scale 0.5
   $ADB -s $D shell settings put global transition_animation_scale 0.5
   $ADB -s $D shell settings put global animator_duration_scale 0.5
   ```
   想更激进可 0.3/0，但 0 会让部分页面闪烁/过渡突变，慎用。
2. **清缓存**（不碰账号/数据）：`$ADB -s $D shell pm trim-caches 999999999999`（会回收缓存，聊天/图片缓存可再生）。**不要** `pm clear` 聊天/登录类 App。
3. **空闲重启**：最快回收 RAM + 重建 zram。**进行中答题/播放/支付时不要重启**；确认空闲再 `adb reboot`。
4. **后台收窄**：给不常用的第三方/App 设"休眠/省电/自动暂停"；华为可在设置里对具体 App 设管理。不得禁 system_server/systemui/HW 核心服务。
5. **WeChat/大 App**：若前台不是它且不常用，可 `am force-stop` 后让用户下次打开；**前台是它时禁止**（会丢进行中小程序/草稿状态）。优先让 App 内收尾/关大页面。

## 验证（动完必须重查）

```bash
$ADB -s $D shell grep -E 'MemAvailable|SwapFree' /proc/meminfo
$ADB -s $D shell ps -A -o RSS,NAME --sort=-RSS | head -10
$ADB -s $D shell logcat -d -b events | grep -c 'am_kill.*LowMem'
```
`MemAvailable` 回升、`SwapFree` 回落/正、LowMem 杀手数下降＝有效；若无变化，问题可能在某个 App 的 VM/堆（看 dropbox 崩溃堆栈）或存储写放大，转 `references/device-maintenance.md` 的崩溃/OOM 排查。

## 不要做

- 别用 `df` 100%（只读系统分区）当"系统盘满"当重启/恢复理由。
- 别在前台/进行中 App 上 force-stop、clear、重启。
- 别给系统服务/launcher 设休眠或禁用。
- 无 root 别试"加 swap 分区/改 zram 大小"，通常做不到且风险高。
- 别只看 `top` 一个 App 下结论；LMK 日志 + 前台 + 交换一起看。