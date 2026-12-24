---
name: android-control
description: 安卓控制 投屏 装App 清存储 微信小程序答题 scrcpy/adb。Use when 控制安卓手机或清理手机
version: 1.1.0
author: Hermes Agent
license: MIT
tags: [android, scrcpy, adb, miui, remote-control, lamda, phone-maintenance]
metadata:
  hermes:
    tags: [android, adb, scrcpy, phone-maintenance]
    related_skills: [hermes-humanlike-ops]
required_commands: [adb, scrcpy]
setup_status: user-required
triggers:
  - android
  - 手机控制
  - scrcpy
  - adb
  - MIUI
  - 远程控制手机
  - 刷课时
  - 学法减分
  - 答题
  - 自动化手机App
---

# Android Control — Mac 控制 Android 设备

Mac mini M4 (macOS 26.5) 上通过 scrcpy 投屏控制 Android，支持 USB 有线、无线调试、FIRERPA lamda 远程控制两种方案。覆盖小米手机 MI 8 和华为平板 MRX-W29。

## When to Use

控制/投屏安卓手机、开关无线调试、清理手机存储、侧载 App、装官方 APK、远程控制手机。

---

## 已知设备

| 设备 | 型号 | IP | USB调试端口 | scrcpy命令 | 备注 |
|------|------|-----|------------|-----------|------|
| 小米 MI 8 | dipper | 192.168.8.204 | 5555 | `~/scrcpy-phone` 选1 | Android 10, MIUI 12, FIRERPA lamda✅ |
| 华为平板 MRX-W29 | HWMRX | 动态读取（实测 192.168.8.248） | 5555 | `~/scrcpy-phone` 选2 | Android 12 |

> 实测：MI8 = 192.168.8.204、平板 = 192.168.8.248，本次都在 192.168.8.x 段；Mac 另有 192.168.0.x 口，但不要假设哪个是 WiFi 段——以设备 `ip route` 的 `src` 或 `adb devices -l` 的 transport 为准。设备 IP 由 DHCP 分配、重启或换网就会变——**绝不把 IP 写死在脚本或命令里**：USB 还连着时用 `adb -s <USB序列号> shell ip route` 取 `src <IP>`；已无线连接时用 `adb devices -l` 里 model:MRX_W29 那条 `IP:端口`（解析规则见坑点 11）。

### 统一入口脚本 ~/scrcpy-phone

两台设备共用一个交互脚本（选 1=MI8，选 2=MRX-W29）。**两台都动态解析/重连，不写死 IP**。往设备里输入文字走 `~/pad-type`（见坑点 19）；scrcpy 的键盘模式不保证文字注入到定制输入法。核心函数按设备 model 参数化：

```bash
ADB=/Users/aimac/.local/bin/adb
find_dev_ip() {    # $1 = adb devices -l 里的 model 值，如 MRX_W29 / MI_8
  $ADB devices -l | awk -v m="$1" '$0 ~ "model:"m && $1 ~ /:[0-9]+$/ {print $1; exit}'
}
find_dev_usb() {
  $ADB devices -l | awk -v m="$1" '$0 ~ "model:"m && $1 !~ /:/ {print $1; exit}'
}
ensure_wireless() {   # 无线在线直接用；掉线则 USB 读 IP → tcpip 重开 → connect
  local ip usb
  ip=$(find_dev_ip "$1"); [ -n "$ip" ] && { echo "$ip"; return 0; }
  usb=$(find_dev_usb "$1"); [ -z "$usb" ] && return 1
  ip=$($ADB -s "$usb" shell ip route 2>/dev/null | grep -o 'src [0-9.]*' | head -1 | awk '{print $2}')
  [ -z "$ip" ] && return 1
  $ADB -s "$usb" tcpip 5555 >/dev/null 2>&1; sleep 3
  $ADB connect "$ip:5555" >/dev/null 2>&1
  find_dev_ip "$1"
}
# 每台设备：无线不通再回退 USB 直连，绝不因 IP 掉线就启动失败
IP=$(ensure_wireless MRX_W29)
[ -z "$IP" ] && { echo "未连接"; exit 1; }
scrcpy -S -s "$IP" --always-on-top --keyboard=uhid --window-title "MRX-W29" "$@" &
```

选 1 走 `ensure_wireless MI_8`，拿不到 IP 就用 `find_dev_usb` 回退 USB 序列号。平板选 2 走本地中继：先运行 `~/pad-wireless.sh`（起 `~/pad-adb-relay.py` 监听 127.0.0.1:15555、目标 IP 每次连接经 `adb mdns services` 自动解析），再用 `find_dev_ip MRX_W29` 拿到中继序列号 `127.0.0.1:15555` 启动——因为 adb 守护进程直连 LAN IP 在本机报 `No route to host`（见坑点 11），中继后两个 WiFi 及换网都可连。改完用 `bash -n ~/scrcpy-phone` 验证语法，再在终端交互输入选项实测启动（后台起、看日志确认设备型号、测完 kill 掉窗口）。中继脚本的技能内副本见 `scripts/pad_adb_relay.py` 与 `scripts/pad_wireless.sh`，装到 `~/` 下执行。

> 注意：新设备首次都要 USB 连一次执行 `adb -s <id> tcpip 5555`；日常无需重开。

---

## 方案 A — scrcpy 投屏控制

scrcpy 在 Mac 上实时显示并控制 Android 屏幕，支持 USB 和无线两种连接方式。

### 安装 scrcpy

```bash
brew install scrcpy
```

> Apple Silicon Mac (M1/M2/M3/M4) 安装 `scrcpy-macos-aarch64`，Intel Mac 安装 `scrcpy-macos-x86_64`。用错版本会报 `exec: No such file or directory`。

### 快速启动脚本

**phone 脚本** (`~/.local/bin/phone`):
```bash
#!/bin/bash
scrcpy -m 1024 -b 15M --max-fps=30 --always-on-top "$@"
```

**pad 脚本** (`~/.local/bin/pad`)：优先用 `~/scrcpy-phone` 选 2（自动解析 IP）；手写时别写死 IP：
```bash
#!/bin/bash
IP=$(/Users/aimac/.local/bin/adb devices -l | awk '/model:MRX_W29/ && $1 ~ /:[0-9]+$/ {print $1; exit}')
[ -z "$IP" ] && { echo "平板未连接"; exit 1; }
exec scrcpy -S -s "$IP" --always-on-top --window-title "MRX-W29" "$@"
```

```bash
chmod +x ~/.local/bin/phone ~/.local/bin/pad
```

### USB 连接（首次）

1. **手机开启 USB 调试**
   - 设置 → 关于手机 → 连续点击「MIUI 版本」7 次 → 开发者选项
   - 开发者选项 → 开启「USB 调试」
   - 小米额外：开发者选项 → 「USB 调试（安全设置）」也需开启，否则无法注入输入事件

2. **USB 连接 Mac**，手机弹出「允许 USB 调试」→ 点「允许」

3. **确认连接**
   ```bash
   adb devices -l
   ```
   输出示例：
   ```
   d0b859af               device product:dipper model:MI_8 device:dipper transport_id:1
   ```

4. **启动 scrcpy**
   ```bash
   phone    # 小米 MI 8
   pad      # 华为平板 MRX-W29
   ```

### 无线连接（日常使用）

**首次设置（需要 USB 插着做一次）:**
```bash
# 开启设备的 TCP/IP 调试模式
adb tcpip 5555
# 拔掉 USB 线
# 注意：tcpip 打印 "restarting in TCP mode port: 5555" ≠ 端口已监听。
# 先用 nc -z -G 3 <IP> 5555 确认端口 OPEN，再 adb connect。
# 端口已 OPEN 却报 "No route to host" 时先分层取证，别反复盲 connect、
# 也别直接归因为路由器/AP 隔离：python 原始 ADB CNXN 握手能拿到设备
# AUTH 回复 = 设备与网络路径正常；再用 tcpdump 抓 en0 看 adb connect
# 时守护进程有没有发出 SYN——零发包 = 本机 adb 守护进程的 connect
# 被本地网络层拦截（与路由器无关），解法是本地中继（见坑点 11）。
# kill-server 只治 server 会话卡住这一种，试一次即可。
adb connect 192.168.8.204:5555   # MI 8
# adb connect <动态读到的IP>:5555  # 平板（见坑点 11）
```

**日常使用（设备未重启时）:**
```bash
adb connect 192.168.8.204:5555
phone
```

**无线 scrcpy 常用参数:**
```bash
scrcpy -s 192.168.8.204:5555 \
  -m 1024 \          # 分辨率上限（省资源）
  -b 15M \           # 视频码率
  --max-fps=30 \     # 帧率限制
  --always-on-top \  # 窗口置顶
  --turn-screen-off  # 关闭手机屏幕但保持控制
```

**关闭设备屏幕但保持控制:**
```bash
scrcpy -s 192.168.8.204:5555 --turn-screen-off
# 或
scrcpy -s 192.168.8.204:5555 -S   # -S 效果同 --turn-screen-off
```

> scrcpy 需要图形窗口：Hermes 前台终端直接跑会被工具拦住（尤其 `nohup ... &` 这种 shell 级后台包装）。用 `terminal(background=true, notify_on_complete=true)` 启动并重定向日志，等 5–10 秒看日志确认 `Device:`/`Renderer`，再 `pgrep -fl scrcpy` 查进程；窗口会在 Mac 上打开。

---

## 方案 B — FIRERPA lamda 远程控制（无需在同一局域网）

FIRERPA lamda 通过云端中继实现远程控制 Android 设备，无需公网 IP 或同一局域网，支持无 Root 使用 Shizuku。

### 安装 lamda 客户端

```bash
pip3 install -U lamda
```

### 服务端部署（安卓手机）

**方式一：Shizuku（无需 Root，推荐）**
1. 手机安装 Shizuku（通过 Play Store 或 APKMirror）
2. 开发者选项 → 开启 USB 调试
3. 用 adb 授权 Shizuku：
   ```bash
   adb shell sh /storage/emulated/0/Android/data/moe.shizuku.privileged.api/start.sh
   ```
4. 启动 Shizuku App，按提示完成授权

**方式二：Root 设备**
直接在设备上安装 lamda 服务端 APK，授予 Root 权限即可。

### 文档参考

- FIRERPA Device Farm: https://device-farm.com/docs/zh/quick-start
- lamda GitHub: https://github.com/firerapA/lamda

### Python 脚本连接控制

```python
import lamda

# 连接到远程设备
client = lamda.Client()
device = client.connect(
    host="<device-host-or-ip>",   # 设备地址
    port=5555,
    use_shizuku=True              # 使用 Shizuku 模式
)

# 控制设备
device.shell("input tap 500 500")  # 点击屏幕坐标
device.shell("input swipe 300 500 600 500 300")  # 滑动
device.screenshot()               # 截图
```

### lamda 常用操作

| 操作 | 代码 |
|------|------|
| 点击 | `device.shell("input tap X Y")` |
| 滑动 | `device.shell("input swipe x1 y1 x2 y2 duration")` |
| 输入文本 | `device.shell("input text 'hello'")` |
| 截图 | `device.screenshot()` |
| 安装 APK | `device.install("app.apk")` |
| 拉取文件 | `device.pull("/sdcard/screenshot.png", "local.png")` |

---

## 华为平板 MRX-W29 特别说明

| 项目 | 值 |
|------|---|
| 型号 | 华为平板 MRX-W29（`model:MRX_W29` / `device:HWMRX`，Android 12，华为桌面 `com.huawei.android.launcher`） |
| IP | 动态读取，WiFi 段 192.168.0.x（见坑点 11） |
| USB 调试端口 | 5555 |
| 连接命令 | `adb connect <读到的IP>:5555` |
| scrcpy 命令 | `scrcpy -S -s <IP> --always-on-top --window-title "MRX-W29"` |

**USB 无线调试配置步骤（每个设备只需一次）:**
1. USB 有线连接平板
2. `adb devices` 确认识别
3. `adb -s <设备ID> tcpip 5555` 开启 TCP 模式
4. 拔掉 USB 线
5. 从 USB 读 IP 后无线连接：`IP=$(adb -s <设备ID> shell ip route | grep -o 'src [0-9.]*' | head -1 | awk '{print $2}')` → `adb connect "$IP:5555"`（详见坑点 9）

**机型归属**：MRX-W29 是华为机，不是小米平板——MIUI 专属项（「USB 调试（安全设置）」、MIUI 屏幕共享、平板助手限制）都不适用，别按 MIUI 流程排查。

---

### 无线调试重启持久化（「重启不掉」能不能做到）

回答这类问题按三层判据实测，不要先答应能做到：

1. **`adb tcpip 5555` 不持久**。它只改运行时属性 `service.adb.tcp.port`，设备重启即丢：`adb shell getprop service.adb.tcp.port` 当下有值，重启后为空；`persist.adb.tcp.port` 为空即无持久化后备。**换 WiFi 不一样**：不关 TCP 模式（`service.adb.tcp.port` 仍有值、设备 `ss` 仍 `*:5555 LISTEN`、`adb mdns services` 仍广播），只是 DHCP 换了 IP、旧 transport 变 `offline`——USB 还在就读新 IP 重 `adb connect <新IP>:5555`，不必重新 `tcpip`；判断「关没关」看端口还在不在监听，别拿旧 IP 连不上就判无线调试关了。
2. **原生「无线调试」（Android 11+）持久**。`settings get global wireless_debugging` 有值、开发者选项里有开关的设备，配对一次后重启自动回来。华为 EMUI 砍掉了这个开关：MRX-W29（Android 12 / EMUI 14）该键返回 `null`、无菜单项，此路不通。
3. **root + build.prop 真正持久**，但要解锁 bootloader（华为解锁码基本不发放）、清空数据、丢保修——明确告知代价，绝不擅自做。

判据顺序：`adb shell su -c id`（有没有 root）→ `adb shell settings get global wireless_debugging`（有没有原生开关）→ `adb shell getprop service.adb.tcp.port`（当前是不是临时 tcpip）。三条都不满足就如实告知没有「重启不掉」的办法，重启后 USB 插一次重开约 30 秒。

**别用 Mac 端 launchd/后台守护在开机后自动下发 `adb tcpip` 来伪装持久化**：守护进程环境里 `adb connect` 持续报 `No route to host`，同一条命令在交互终端里却成功——守护进程与交互 shell 的 adb server 会话上下文不同。想靠自动重连绕过设备端限制会白花时间，实测跑不通。

## 设备维护（存储清理 / 装 App）

清理和装 App 的完整流程、可删与绝不能删的清单、APK 校验、**升级不丢配置（包名变更判断、adb backup 盲区、用 dex 扫类名定位隐藏迁移入口、离线导出/导入实测流程）**见 `references/device-maintenance.md`。
铁律：清理前先分类并向用户确认范围；账号数据、刷机备份、lamda 运行时一律不动。

## 性能排障（设备变慢/卡顿）

变卡先按 `references/performance-triage.md` 取证，别凭"存储满"下结论。铁律：判内存/交换压力看 `MemAvailable` + `SwapFree` + LMK 日志——**`/` 显示 100% 常是只读 erofs 系统镜像，正常**；前台 App 还在用时绝不 `am force-stop` 它，先让用户收尾。
升级铁律：包名或大版本变了，**不要**直接搬数据目录或改包名 restore，先扫 dex 找 App 自带的迁移 Activity。

## 关闭系统 OTA 自动升级（小爱音箱 X08A 实测配方）

目标：让设备不再自动/静默升级（改机后最怕升级回滚被删改）。**不要删 /system 里的 APK**——`ro.boot.veritymode=enforcing` 的设备删系统文件会 verity 校验失败无法开机。

### 1. 定位升级包与 OTA 端点

```bash
ADB=/Users/aimac/.local/bin/adb; D=<设备>
$ADB -s $D shell "pm list packages | grep -iE 'upgrade|ota|update|firmware'"
# X08A 命中：com.xiaomi.mico.romupdate
$ADB -s $D shell "pm path com.xiaomi.mico.romupdate"   # /system/priv-app/MicoRomUpdate/MicoRomUpdate.apk
$ADB -s $D pull /system/priv-app/MicoRomUpdate/MicoRomUpdate.apk ./x.apk
unzip -o -q x.apk -d x && strings -a x/classes*.dex | grep -oE 'https?://[a-zA-Z0-9._/-]+' | sort -u
# X08A 唯一 OTA 端点：https://api.miwifi.com/rs/grayupgrade/v2/
```

同时确认风险等级：`getprop ro.boot.slot_suffix; getprop ro.build.ab_update` → `_b` + `true` = A/B 分区，后台写完 B 槽重启即静默升级，必须关。

### 2. 三重封锁（缺一不可）

```bash
$ADB -s $D shell "pm disable-user --user 0 com.xiaomi.mico.romupdate"
$ADB -s $D shell "su 0 pm hide com.xiaomi.mico.romupdate"        # 必须 su 0，shell 报 MANAGE_USERS SecurityException
$ADB -s $D shell "su 0 pm suspend --user 0 com.xiaomi.mico.romupdate"
$ADB -s $D shell "dumpsys package com.xiaomi.mico.romupdate | grep 'User 0:'"
# 目标：hidden=true suspended=true enabled=3
```

### 3. 坑：persistent 应用禁用后进程仍被 AMS 拉起

`dumpsys package` 里 `flags=[SYSTEM HAS_CODE PERSISTENT ...]` 的应用，`pm disable-user` 之后 AMS 仍会反复重启它的**空壳进程**（父进程 zygote，`kill -9` 秒级重生，PID 变但进程名在）。这是 Android 9 restartPersistentApps 不查 PM enabled 状态，不是没禁用成功。
**重启一次后该进程就彻底不起了**（hidden=true 生效，AMS 不再启动它），所以判断标准必须是「重启后 `ps -A | grep <包>` 为空」，不是「kill 后立即为空」。

### 4. 坑：pm hide 会把 enabled 状态冲回 DEFAULT

执行 `pm hide` 后 `enabled=3` 变 `enabled=0`（DEFAULT），且**重启后 enabled 恒为 0**（hidden 与 enabled 在 package-restrictions 里互斥落盘）。
结论：别执着于 enabled=3。真正持久的是 `hidden=true` + `suspended=true`，两者重启后保持，且足以让包不可见、组件不解析、进程零启动。要 enabled=3 就在每次开机后补一条，非必需。

### 5. 运行时兜底（iptables 封该 app 出站，重启丢失）

```bash
APPUID=$($ADB -s $D shell "dumpsys package com.xiaomi.mico.romupdate | grep -m1 'userId=' | sed 's/.*userId=//'" | tr -d '\r')
# X08A = 10022 (u0_a22)
$ADB -s $D shell "su 0 iptables -I OUTPUT 1 -m owner --uid-owner $APPUID -j REJECT"
```
设备无 Magisk/init.d 时此规则重启即丢，只作本次运行加固；主线防线仍是 hidden+suspended。
**变量名别用 `UID`**：bash 里 `UID` 是只读变量，赋值静默失败会拿本机 uid（501）去封设备，误封无关 uid。用 `APPUID`。

### 6. 验收清单（缺一项不算关掉）

```bash
$ADB -s $D shell "ps -A | grep <包>"                                   # 空
$ADB -s $D shell "pm list packages | grep <包>"                        # 空（已隐藏）
$ADB -s $D shell "su 0 logcat -c; am broadcast -a com.xiaomi.mico.romupdate.action.CHECK_UPDATE"
$ADB -s $D shell "su 0 logcat -d | grep -iE 'grayupgrade|api.miwifi.com|<包日志TAG>'"   # 空 = 广播无响应
$ADB -s $D reboot   # 重启后再跑一遍上面三条，全部为空才算持久
```

### 7. 恢复升级

```bash
$ADB -s $D shell "su 0 pm unsuspend --user 0 com.xiaomi.mico.romupdate"
$ADB -s $D shell "su 0 pm unhide com.xiaomi.mico.romupdate"
$ADB -s $D shell "pm enable --user 0 com.xiaomi.mico.romupdate"
$ADB -s $D shell "su 0 iptables -D OUTPUT -m owner --uid-owner 10022 -j REJECT"
```

### 8. 别封 mqtt/云端通道

`com.xiaomi.mico.mqtt.service` → `broker.miwifi.com` 承载语音/控制等全部云端功能，封它会废掉音箱。升级只需封 romupdate 一条链，云端即便下发 force-update 指令也没有可执行的安装器。

## 删除设备上的「影视」应用（X08A 真删配方，已实测）

**先找对目标**：影视不是只有 launcher 内嵌模块，/system/app 下另有三份独立 APK，删掉它们对应平台的内容会真变空白。

```bash
ADB=/Users/aimac/.local/bin/adb; D=<设备>
$ADB -s $D shell "su 0 find /system -maxdepth 3 -iname '*.apk' | grep -iE 'youku|qiyi|tencent|video|tv'"
# X08A 命中：/system/app/Youku(20M) /system/app/TxVideo(6M) /system/app/iQIYISDK(46M)
# 包名：com.youku.iot / com.tencent.qqlive.audiobox / com.qiyi.video.speaker
# 注意：这三个包 installed=false（pm path 无输出、pm list 默认不显示），务必用 pm list packages -u 查
```

### 真删步骤（verity 已关 → remount / → rm）

```bash
$ADB -s $D root                                    # userdebug 可用
$ADB -s $D shell "su 0 mkdir -p /data/local/tmp/tv_backup && su 0 cp -a /system/app/Youku /system/app/TxVideo /system/app/iQIYISDK /data/local/tmp/tv_backup/"
$ADB -s $D disable-verity                          # 输出“Verity already disabled on /”也照旧执行
$ADB -s $D reboot && sleep 30 && $ADB -s $D wait-for-device
$ADB -s $D root
$ADB -s $D shell "su 0 mount -o rw,remount /"      # 关键：挂载点是 / 不是 /system（/system 不在 /proc/mounts）
$ADB -s $D shell "su 0 rm -rf /system/app/Youku /system/app/TxVideo /system/app/iQIYISDK"
$ADB -s $D shell "su 0 sync; su 0 mount -o ro,remount /"
$ADB -s $D reboot
```

**验证**：`pm list packages -u | grep -iE 'youku|qqlive|qiyi'` 为空；界面「腾讯视频」「优酷」「抖音」tab 全部变空白灰块（已截图核实）。

### 必踩的坑

1. **点左侧「爱奇艺」图标会触发应用商店自动下载安装完整版爱奇艺**（实测 30 秒内装上 17.9.0，`firstInstallTime` 就是点击时刻）。删了 APK 后必须顺手禁掉下载页：
   `su 0 pm disable --user 0 com.xiaomi.mico.appstore/com.xiaomi.mico.appstore.AppDownloadStatusActivity`，否则一点图标就装回来。
2. **`ro.boot.veritymode` 仍显示 enforcing 不代表不能写**：`disable-verity` 会提示 “Verity already disabled on /”，之后 `mount -o rw,remount /` 就能写；写完 `mount -o ro,remount /` 恢复只读。
3. **别封 `display.api.mina.mi.com`**：它同时承载语音通道，封了立刻 `MICO.brainlog: Channel:start: failed to connect`，语音全废。
4. 删完清残留：`/data/data/com.qiyi.video.speaker`、`/data/system/package_cache/*/iQIYISDK-*`、`/data/dalvik-cache/arm/system@app@*@classes.*`。

### 恢复：把删掉的系统 app 装回去

备份是 `cp -a` 到 `/data/local/tmp/<dir>/`，恢复就是反向拷回 + 重启（PM 会重新扫描）：

```bash
$ADB -s $D root && sleep 2
$ADB -s $D shell "su 0 mount -o rw,remount /"
$ADB -s $D shell "su 0 cp -a /data/local/tmp/app_backup/MicoAppStore /data/local/tmp/app_backup/MicoVoip /system/app/"
$ADB -s $D shell "su 0 sync; su 0 mount -o ro,remount /"
$ADB -s $D reboot
$ADB -s $D shell "pm list packages -s" | grep -iE '<包名片段>'   # 验证已回 PM 表
```

`cp -a` 必须保留（连同 selinux 上下文、权限、时间戳），用普通 `cp` 丢 seclabel 会导致包加载失败。**拷完必须重启**才进 PackageManager 表。

**排查铁律**：自己删过系统 app 后设备出现异常（卡顿、忙音、服务反复断），**先把删的恢复回去再判断**，不要直接归因于“我删错了”。本次实测：把被删的 6 个系统 app 全恢复后，异常（MQTT 反复断）依旧存在 → 根因在设备内存/云端长连接，不在删除。恢复动作本身是一个高性价比的排除法，不做就只能在猜测上打转。

### 删不掉的剩余部分

「推荐/剧集/电影/综艺/儿童」tab 是小米自家影视内容流（mitv），**无独立 APK**，由 launcher 主 API 下发、与小爱语音共用服务器。封接口 → 语音断；删 MicoLauncher.apk → 小爱语音全废。所以只能做到：第三方平台（优酷/腾讯/爱奇艺/抖音）tab 全空白，小米自家推荐位仍在。这一边界必须向用户说明，不要承诺“整个视频页消失”。

### 早期无效尝试（不要再浪费时）

1. **iptables 按 SNI 字符串封**：规则能插入、`xt_string` 模块在，但 HTTP/2 连接池复用后不再握手，SNI 不再出现 → 拦不住。
2. **hosts bind mount**（未破 verity 时）：mount 看似成功（`/proc/mounts` 显示 userdata→/system/etc/hosts）、shell `cat` 能读，但 app 解析走 netd，**netd 在独立 mount namespace 看不到 bind mount**，`ping` 仍解析到 fake-ip。设备无 `nsenter`。
   → 破 verity 后直接改 **真实 `/system/etc/hosts` 文件**则有效（`ping` 立即返回 127.0.0.1），但仅靠它删不掉小米影视流。

### 刷机包 / A-B 槽状态取证（不刷也能查清楚）

用户说“刷机包刷进去”时，**先取证再动手**，大部分情况不用刷：

```bash
ADB=/Users/aimac/.local/bin/adb; D=<设备>
$ADB -s $D shell "su 0 bootctl get-current-slot"        # 0=A, 1=B = 当前跑的槽
$ADB -s $D shell "su 0 bootctl get-number-slots"
# 切槽（只在必要时用，起不来要拆机接内部USB进BROM）
# $ADB -s $D shell "su 0 bootctl set-active-boot-slot 0"
```

**判别某槽 system 是什么版本**：`pm list packages -s` 只能看到当前槽。对比全盘备份里的 `system_a.bin` / `system_a_patched.bin` 用 debugfs 列目录：

```bash
DBG=/opt/homebrew/opt/e2fsprogs/sbin/debugfs   # brew install e2fsprogs
$DBG -R "ls -p /system/app" system_a.bin      | sed 's|.*/\([^/]*\)/[0-9]*/$|\1|' | sort > /tmp/a.txt
$DBG -R "ls -p /system/app" system_a_patched.bin | sed 's|.*/\([^/]*\)/[0-9]*/$|\1|' | sort > /tmp/p.txt
diff /tmp/a.txt /tmp/p.txt                    # 这就是补丁到底改了什么
```

**boot.img 差异比对**（找出 patched boot 改了什么）：解析 ANDROID! 头 → 按 page 对齐取 ramdisk → gunzip 得 cpio → 按 newc 格式解析条目算 md5。X08A 实测 patched boot **只改了 `prop.default`**（ro.secure/ro.adb.secure/ro.debuggable + `persist.sys.usb.config=mtp,adb,adb` 重复 adb）——这个重复值大概率就是刷后起不来的原因。

**铁律**：如果刷机包会删掉 `MicoWakeup` / `MicoAssistant`，而用户又要求保留小爱语音，**不要刷**——直接在运行系统删掉包里其余 app 效果相同，零砖风险，且保留语音。删前把目录 `cp -a` 到 `/data/local/tmp/app_backup/`。

**有 root + 系统分区可写时，能真正做到重启不掉（X08A 实测）**：写一个独立的 init 脚本 `/system/etc/init/adbtcp.rc`，两个触发点缺一不可——

```bash
ADB=/Users/aimac/.local/bin/adb; D=<设备>
$ADB -s $D root && sleep 2
$ADB -s $D shell "su 0 mount -o rw,remount /"      # 挂载点是 /，不是 /system
$ADB -s $D shell "su 0 sh -c 'cat > /system/etc/init/adbtcp.rc <<EOF
on boot
    setprop service.adb.tcp.port 5555
on property:sys.boot_completed=1
    setprop service.adb.tcp.port 5555
    start adbd
EOF'"
$ADB -s $D shell "su 0 chmod 644 /system/etc/init/adbtcp.rc; su 0 sync; su 0 mount -o ro,remount /"
```

为什么两条都要：`on boot` 让插着数据线开机时 tcp 端口立刻生效；`on property:sys.boot_completed=1` 里的 `start adbd` 必不可少——adbd 的 service 定义带 `disabled`（见 `/init.usb.rc`），只会被 USB 配置属性 trigger 拉起，**只接电源不插数据线时 USB 不枚举、adbd 根本不会启动**，光设端口没用。写完重启验证 `getprop service.adb.tcp.port` = 5555 且 `nc -z <ip> 5555` OPEN。

前提：verity 已关（`adb disable-verity`）。若系统盘 remount 失败，这条走不通，回落到 USB 重开。

## 熄屏 / 锁屏下操作

用户锁屏后 adb 操作不中断；点亮、判定锁屏态、调 PIN 盘解锁的完整命令见 `references/headless-operation.md`。
铁律：PIN 只在会话内存用，不落盘。

## App 界面自动化（刷课时 / 答题 / 填表）

看页面 → dump 控件拿 bounds → `input tap` 的固定循环、引导页翻页、登录墙处理、输入框与重试次数陷阱、**H5/WebView 页 dump 拿不到控件时的切片 OCR 定位法**、**微信小程序（AppBrandUI）答题：dump 只吐空节点 → 用 macOS Vision bbox OCR（一次带坐标，别切片）+ 练习模式「显示答案」读 App 自己的答案循环（`scripts/pad_quiz.py`）**、**视频/课件播放页的播放/暂停判据与进度阅读**、政务业务审核闸门、长时挂机学习的屏幕常亮/轮询/随机人脸抓拍交接、原生考试页答题与看图题交接见 `references/app-ui-automation.md`。
铁律：不主动索要密码；用户主动给出自己设备的凭据并要求代填时照做，密码值不落盘、不复述。

### 答案来源、评分边界与知识库（先判再选脚本）
- 练习/显示答案路线（`pad_quiz.py`）：点盲点显示答案 → OCR 读 `正确答案：XX`/对错 → 回作答态 → 点选项/提交 → 读“答对/答错”与下一题。答案来自 App 页面，不是 Hermes 知识库；“答对”只代表这次提交，不能替代题号/分数核对。页面答案键/重答规则会误判（已答对题重答会判错），所以不要把“答对”当唯一验证。
- 无答案页自动答（`pad_exam.py`）：OCR 题干/选项 → LLM（默认 deepseek-flash，图片题多模态）出字母 → 点选项/下一题。不是查知识库，也没有独立评分后台；提交后 App 才评分，脚本无每题反馈，只有交卷成绩。deepseek-flash 可能 content 为空、reasoning_content 里有答案，别只抓 content。
- 已知字母点选（`pad_know.py`）：不是知识库，只接收你/模型给的字母，按 OCR 文本定位选项、点选、点下一题、回读；不推理、不查库，无每题反馈，只能交卷看分。
- 没有统一“后台评分”：练习页 App 自己评分；模拟考试提交后才评分；脚本只负责识别/取答案/执行。要独立知识库或作答依据，必须先有题-答案/知识点数据，否则只能 LLM/人工。
- 选脚本：有“显示答案”→`pad_quiz.py`；无答案页需自动答→`pad_exam.py`；答案已定→`pad_know.py`。不要为了“更准”乱换路线，先看页面有没有答案源/是否需要推理。

**小程序/App 选路判据（平板 vs 电脑端先实测再选，别凭印象推荐）**：用户问「设备 A 上操作还是电脑上登录来操作哪种好」时，先并行实测两端登录态与可达性——平板侧 `adb devices -l`（USB/无线任一 `device` 即通）+ 唤醒截图读屏；电脑侧查目标 App 是否安装、是否在运行/已登录（`pgrep -fl <App>` 为空多半未登录）。平板已登录在用、adb 在线时优先走平板：注入是系统级 `input tap`，不依赖窗口焦点；电脑端要么未登录需扫码，要么小程序跑在独立窗口里、GUI 自动化锁窗点位可靠性差，部分课程小程序还限定移动端环境。平板的唯一门槛是锁屏——解一次锁（见坑点 25），之后截图识别→点选→推进的循环与电脑端一致。

**长任务实时盯屏铁律**：挂机学习/答题这类长时任务，禁止用单个长 `sleep 280` 阻塞完再看——脚本早就跑完却迟迟没发现＝浪费时间，用户明确不满过。正确做法：`terminal(background=True, notify=[完成标志性文字])` 事件驱动，完成瞬间就收到通知；或每 15–30 秒短轮询状态/完成标记文件。检测到终态（提交成功 / 去考试 / 学习完成 / 累积学时已满）当轮立刻推进下一步并向用户汇报，不空转、不中途分神做别的。**用户的长时播放约定（2026-12-14 明确）**：按课程时间点分段——到点就提醒/闹钟进入下一段，不要一次连续刷到底；进度定期发到 QQbot 让用户看到进展；不要打开无关页面、不要自己去处点开（用户明确"不要去到处打开"），只按既定清单推进。

**答题/刷题进行中绝不退出当前页或摸导航**：用户明确「不要乱退出操作页面，直接在我打开的页面答题就行」。想试加速方案（无障碍设置、调试开关、抓包）时改用**不离开页面的纯 adb 命令**（如 `settings put secure enabled_accessibility_services …`）或等本轮后台跑完再试；正在跑的后台脚本改了文件不影响它，但不要同时动手测。

## 坑点汇总

### 1. ~/scrcpy-phone 选1启动不了 / 报 "Could not find ADB device 192.168.8.204:5555"
**首要根因：脚本把 MI8 无线地址写死了，而无线会掉线**——`adb devices -l` 里只剩 USB 序列号（`d0b859af`）时，写死的地址必然连不上。修法是把两台设备都改成 `ensure_wireless <model>` 动态解析（无线掉了就用 USB 读 IP → `tcpip 5555` 重开 → `connect`），仍拿不到 IP 就回退 USB 序列号直接 `-s <USB>` 启动（见统一入口脚本段）。**绝不在启动脚本里写死任何设备 IP**——IP 由 DHCP 分配，重启/换网/休眠都会变。

若 USB 也不在列表里，才是无线调试未开启或未授权：需要 USB 连一次执行 `adb -s <设备ID> tcpip 5555` 后才能无线连接。
首次连接 USB 时手机会弹出「允许 USB 调试」，必须点「允许」才能继续，否则 `adb devices` 显示 `unauthorized`。

**排查顺序：**
1. 下拉通知栏 → 点击 USB 通知 → 确认是「文件传输(MTP)」或「PTP」，不是「仅充电」
2. 开发者选项 → USB 调试已开启
3. 小米额外：开发者选项 → 「USB 调试（安全设置）」已开启
4. 重新插拔 USB 线，等待授权弹窗 → 点「允许」

**持续 unauthorized（重插 USB、重启 adb 都不弹窗或点了「允许」仍不行）：**
Mac 侧 ADB RSA 公钥与手机记录不一致（旧 key 残留、对话框曾被误拒绝）时，删掉密钥强制重新生成并触发全新授权弹窗：
```bash
rm -f ~/.android/adbkey ~/.android/adbkey.pub
adb kill-server && adb start-server
adb devices -l   # 手机上此时弹出「是否允许 USB 调试」→ 点「允许」（勾选「一律允许」）
```
删 key 后 adb 下次连接自动生成新 keypair，手机把它当新电脑重新询问，这是唯一能绕开"记住的拒绝状态"的办法。

### 2. scrcpy 找不到 adb
scrcpy 硬编码在 `~/.local/bin/adb` 找 adb，PATH 有没有都不行。

**修复（M4 Mac mini）:**
```bash
ln -sf ~/adb-tools/platform-tools/adb ~/.local/bin/adb
```

**验证 adb 正常:**
```bash
adb kill-server && sleep 2 && adb start-server && adb devices -l
```
正常输出示例：
```
d0b859af               device product:dipper model:MI_8 device:dipper transport_id:1
```

### 3. "At most one device selector option may be passed"
同时传了 `-s`（指定设备）和 `--tcpip`（TCP/IP 模式），二选一，不能共存。
```bash
# 错误 ❌
scrcpy -s 192.168.8.248:5555 --tcpip=192.168.8.248:5555

# 正确 ✅
scrcpy -s 192.168.8.248:5555
```

### 4. 无线调试需要同一局域网
`adb connect` 和 scrcpy 无线模式要求 Mac 和手机在同一网段。Mac mini M4 有线网卡 192.168.8.x，无线网卡 192.168.0.x；手机/平板走 WiFi 拿到的是 192.168.0.x，无线 adb 必须在该段，不要拿旧的有线段 IP 去 connect。

### 5. MIUI 屏幕共享限制
MIUI 的「屏幕共享」需要对方有小米 App，scrcpy 不依赖 MIUI，可正常使用。

### 6. Android 10 音频不支持
scrcpy 在 Android 10 上不支持音频（需 Android 11+），投屏无声音属正常现象。

### 7. 多设备冲突
USB 和无线同时连接时 `adb devices` 显示两个设备，不带 `-s` 的命令报 `more than one device/emulator`。**优先给每条 adb 命令加 `-s <目标>`，不必拔 USB**——开无线调试时本来就需要 USB 在线读 IP。只有确实要跑不带 `-s` 的批量命令时才 `adb disconnect <USB设备ID>`。

### 9. 华为平板 MRX-W29 无无线调试开关（EMUI 定制，非单纯旧版 Android）

部分华为 EMUI / 旧版 Android 设备系统设置里没有「无线调试」开关（MRX-W29 是 Android 12 / EMUI 14，同样没有，`settings get global wireless_debugging` 为 `null`），无法直接点开。正确流程：

```bash
# Step 1 — USB 有线连接平板（确保平板已授权 USB 调试）
adb devices -l
# 输出: S8M6R20A27000680 device ... model:MRX_W29

# Step 2 — 通过 USB 开启 TCP 调试模式（无需平板操作）
adb tcpip 5555
# 输出: restarting in TCP mode port: 5555

# Step 2.5 — 从 USB 读当前 IP（DHCP 会变，绝不写死）
IP=$(adb -s S8M6R20A27000680 shell ip route | grep -o 'src [0-9.]*' | head -1 | awk '{print $2}')

# Step 3 — 等待 3 秒后无线连接
sleep 3 && adb connect "$IP:5555"
# 输出: connected to <IP>:5555

# Step 4 — 验证
adb -s "$IP:5555" shell echo "wireless OK"
# 输出: wireless OK ✅
```

**之后 USB 线可拔掉**，无线连接持续有效。设备重启后需重新走 Step 1-3——`adb tcpip` 不跨重启，想免 USB 自动恢复的判据见「无线调试重启持久化」一节。

### 10. 设备重启后先查连接，不要假设无线失效

重启后**先** `adb devices -l` 看无线是否还在，再决定要不要 USB：设置过 `persist.adb.tcp.port` 的设备重启后无线会自己回来，没设置的才需要 USB 重开。重启后立刻连也可能短暂未就绪，隔几秒重查一次。

**重启后第一次访问内部存储前必须解锁屏幕**：未解锁时 `/storage/emulated/0` 写文件报 `Required key not available`（FBE 密钥未加载），`/sdcard` 的符号链接链也可能暂时指向不存在的目标。先按 `references/headless-operation.md` 用 PIN 解锁，再 `cp`/`mkdir`。这条不是 adb 断连，命令能跑但文件操作失败，容易误判成 root 或目录问题。

### 11. 排查平板无线调试是否开启

平板无线调试已开启但端口不通（`adb connect` 报 `Connection refused`）：
- 平板可能切换了 IP → USB 还连着时用 `adb -s <USB序列号> shell ip route` 直接读当前 IP（输出中 `src <IP>` 即设备地址），免翻手机设置；已无线连接则从 `adb devices -l` 解析：
  ```bash
  /Users/aimac/.local/bin/adb devices -l | awk '/model:MRX_W29/ && $1 ~ /:[0-9]+$/ {print $1; exit}'
  ```
  **解析 `adb devices -l` 必须匹配第一字段 `$1`，不能把 `:端口$` 锚到整行末尾**——`-l` 会在地址后追加 `product:`/`model:`/`transport_id:` 等元数据，行尾根本不是端口。BSD awk 不支持 `{4}` 这类区间量词，用 `+` 或显式重复字符。
- 无线调试端口可能变了 → 去设置 → 开发者选项 → 无线调试查看当前端口
- 平板和 Mac 不在同一网段 → 无线 adb 要同在 192.168.0.x（Mac 的 WiFi 段），USB 调试才是 192.168.8.x；别拿有线段的旧 IP 去 connect
- `adb connect` 报 `No route to host` 时按层排查，不要默认是路由器隔离。先 `adb kill-server && adb start-server` 试一次（治 server 会话卡住）；仍失败就分层取证：设备侧 `getprop service.adb.tcp.port` + `ss -tlnp | grep 5555`（看是否仍 LISTEN）、`adb mdns services`（看 adbd 是否还在广播）、Mac 侧 `nc -vz <IP> 5555` + python 原始 ADB CNXN 握手（设备回 AUTH = 设备与网络路径正常）。若 nc/握手正常而只有守护进程连不上，再用 `sudo tcpdump -i en0 -nn -w /tmp/cap.pcap host <设备IP>` 抓包验证守护进程是否发出 SYN：零发包 = 本机守护进程的 LAN connect 被拦截，与路由器无关；re-`tcpip`、换 adb 二进制、反复 connect 都治不了。解法 = 本地中继：脚本起在 `127.0.0.1:15555`，守护进程连中继、中继按 mDNS 解析目标 IP 转发（`scripts/pad_adb_relay.py` + `scripts/pad_wireless.sh`，装到 `~/`）；两 WiFi 段与换网后重连都自动跟随新 IP。前提仍是设备已 USB 开过 `adb tcpip 5555`；本次无线彻底不可用时回退 USB（规则见坑点 16）。

### 12. Hermes 终端里 adb 不在 PATH
Hermes 的 shell 找不到 `adb`，但符号链接 `~/.local/bin/adb` 已存在 → 所有 adb 命令用全路径 `/Users/aimac/.local/bin/adb`，或在命令前 `export PATH="/Users/aimac/.local/bin:$PATH"`。scrcpy 自己硬编码该路径（见坑点2），不受影响。

附带坑：本地 shell 会展开双引号里的 `$(...)`，`adb shell "echo $(getprop service.adb.tcp.port)"` 会在 Mac 本地执行 getprop（报 command not found、值为空）从而误判设备属性。逐条写 `adb shell getprop <prop>`，或用单引号包住整个远端命令串。

### 13. 清理把账号或刷机备份删掉
按 `references/device-maintenance.md` 的三类清单执行。聊天软件的媒体缓存可再生可删，但账号目录、`MicroMsg`、刷机镜像、`/data/local/tmp/server` 删了会导致重新登录或设备变砖。

### 14. `magisk --stop` 会摧毁 root，直到重启
`magisk --stop` 不是"重启守护进程"——它移除**所有** Magisk 更改：`su` 二进制消失、magiskd 进程消失、magisk 挂载消失，之后 `su` 全路径都报 `inaccessible or not found`，只能重启设备让 init 重新注入才能恢复。
想让 DenyList 或新配置生效时，正确做法是 `am force-stop <pkg>` 后重新拉起 App，或直接重启设备；**绝不在没有明确目的时执行 `magisk --stop`**，尤其不要在一条组合命令里顺手带上它——它会静默生效，而同一行后面的 `su` 调用才报错，容易被误判成"命令没生效"。

### 15. 根检测 App 闪退 ≠ 包坏了
银行/政务 App 在 root 设备上由加固库在 `JNI_OnLoad` 主动 `abort`。诊断顺序与 Zygisk DenyList 修复步骤见 `references/device-maintenance.md` 的"Root 设备上的 App 闪退"。
**不要**因为日志里出现 `ClassNotFoundException` 或 ABI 字样就去换 arm64 包——官方各渠道 MD5 相同时根本没有第二个包。

### 16. 无线 adb 断了先别重连：USB 还在线就直接走 USB

设备熄屏/休眠后无线 `adb connect` 可能报 `Network is unreachable`，但 `adb devices -l` 里 USB 那条往往仍是 `device`。此时别折腾重连或扫网段，直接给每条命令加 `-s <USB序列号>` 继续操作——无线只是通道，USB 一样能注入输入、截图、dump。任务收尾再视需要恢复无线。

USB 那条本来就不在 `adb devices` 里时（线没插），让用户插一条 USB 后再 `adb devices` 取序列号；物理插线只能用户做，别用扫网段/反复 `connect` 代替。拿到序列号后全会话统一 `-s <序列号>`，比 DHCP IP 稳定，也不用再重 `tcpip`。

### 17. SmsForwarder v3.5.0 换包名后权限全丢（免 root 修复）
v3.5.0 把包名从 com.idormy.sms.forwarder 改成 cn.ppps.forwarder，Android 运行时权限跟包名走，从旧版迁移后新包名所有权限 granted=false（READ_SMS/RECEIVE_SMS 等还带 AUTO_REVOKED），app 报权限不足——这不是需要 root，重新授权即可。
修复（USB adb，无需 root）：`pm grant cn.ppps.forwarder android.permission.<PERM>`，PERM 遍历 READ_SMS / RECEIVE_SMS / RECEIVE_MMS / RECEIVE_WAP_PUSH / READ_CALL_LOG / READ_PHONE_STATE / READ_PHONE_NUMBERS / READ_CONTACTS / GET_ACCOUNTS / ACCESS_FINE_LOCATION / READ_EXTERNAL_STORAGE 等 app 请求过的全部运行时权限。
通知读取（验证码短信关键）：组件 `cn.ppps.forwarder/.service.NotificationService`，追加到 `settings put secure enabled_notification_listeners`（保留原有条目，冒号拼接，不要覆盖）。
保活：`dumpsys deviceidle whitelist +cn.ppps.forwarder`。
华为自启动：appops 无 AUTO_START 操作，只能在 app 内「开机启动」跳系统设置手动开。
验证：`dumpsys package cn.ppps.forwarder` 的 User 0 runtime permissions 全 granted=true；输出里 User 130 那段 granted=false 是副用户，忽略。

### 21. 「XX 屡次停止运行」弹窗翻来覆去（崩溃循环 / OOM）

不用看表面现象，先抓真堆栈再动手，三步定位：

```bash
ADB=/Users/aimac/.local/bin/adb
# 1) 取崩溃堆栈（dropbox 比 logcat 全，重启后仍留）
$ADB shell dumpsys dropbox --print > /tmp/dropbox.txt
python3 -c "
import re; d=open('/tmp/dropbox.txt',errors='ignore').read()
for b in d.split('Process: <包名>')[1:]:
    e=re.search(r'(java\.lang\.\w+Error[^\n]*)',b); a=re.search(r'at (<包名>[^\n]*)',b)
    print(e.group(1)[:120] if e else '?'); print('  ',a.group(1)[:90] if a else '?')"
# 2) 谁在把它反复拉起来（关键！）
$ADB shell dumpsys activity services <包名> | grep -E "Client AppBindRecord|restartCount|crashCount"
# 3) 堆限额 —— OOM 类崩溃必看
$ADB shell getprop dalvik.vm.heapgrowthlimit   # App 实际可用堆上限
$ADB shell getprop dalvik.vm.heapsize          # 理论上限
$ADB shell getprop ro.config.low_ram           # true = 系统按低内存收紧堆
```

**典型形态：** `OutOfMemoryError: Failed to allocate a 68707880 byte allocation ... max allowed footprint 109589800` 固定字节数 + 固定某一行的 `okhttp3.ResponseBody.string()` —— 老版本 App 把巨大 HTTP 响应一次性读成 String（65.5MB 字节 → UTF-16 String 需约 131MB），堆上限 128MB 必然炸。**只要 App 运行就会炸**，所以光清缓存/清数据没用，必须让它不运行或给它更大堆。

**止血顺序（已实测）：**

```bash
P=<包名>
# a) 先备份登录态再动
$ADB shell "su 0 tar czf /data/local/tmp/p.tgz -C /data/user/0/$P shared_prefs"
$ADB pull /data/local/tmp/p.tgz ./ && $ADB shell "su 0 rm /data/local/tmp/p.tgz"
# b) 禁掉“被拉起”的两个入口（service 名从第 2 步 dumpsys 里读）
$ADB shell "su 0 pm disable --user 0 $P/.service.XXXService"
$ADB shell "su 0 pm disable --user 0 $P/com.xiaomi.push.service.XMPushService"
# c) 补禁推送/自启 receiver（开机链路）
$ADB shell "su 0 pm disable --user 0 $P/.framework.push.PushReceiver"
$ADB shell "su 0 pm disable --user 0 $P/com.xiaomi.push.service.receivers.NetworkStatusReceiver"
$ADB shell "su 0 pm disable --user 0 $P/com.xiaomi.push.service.receivers.PingReceiver"
# d) 降权后台 + 止进程
$ADB shell "su 0 cmd appops set $P RUN_IN_BACKGROUND ignore"
$ADB shell "su 0 am force-stop $P"
$ADB shell "su 0 sync"
```

**验证必须包含重启**（开机广播是崩溃循环的主要复燃点）：记录 `dumpsys dropbox | grep -c <包名>` → `adb reboot` → 开机后连续观察 ≥2 分钟「进程数恒 0 + 崩溃数不增 + 截图无弹窗」。只验证“当前没崩”不算修好。

**坑：system app 的组件级禁用重启后会丢**。`dumpsys package` 里 `Package Changes: Sequence number=0` 且 `disabledComponents` 变少 = 状态被重置。补禁后 `su 0 sync` 落盘；仍反复丢就直接包级禁用 `pm disable-user --user 0 <包名>`（持久、可逆）。

**看绑定方报错别误判为故障**：调用方（如 `com.xiaomi.micolauncher` 绑 `com.xiaomi.smarthome/.service.MiuiService`）在服务被禁后只会打 `W ActivityManager: Unable to start service ... not found`，**不会崩也不会弹窗**，属正常降级。副作用：依赖该服务的功能（如米家设备控制）会失效，需向用户说明并给恢复命令 `pm enable --user 0 <包名>/<组件>` + `pm enable $P`。

### 18. 坐标点击全落空先查屏幕方向
`input tap` 点首页图标却进资讯、点卡片却跳导航，多半是**横竖屏翻转**导致坐标基准错了，不是控件不可点。同一台设备不同场次会在 `1600x2560`（竖）和 `2560x1600`（横）间切换，视频类页面尤其容易转横屏。每次写死坐标前先用 dump 的 bounds 现取（wrt 当前方向）。同一台设备不同场次会在 `1600x2560` 和 `2560x1600` 间切换，视频类页面尤其容易转横。注意 `wm size` 只报物理尺寸、不随旋转变化，`screencap` PNG 和 dump bounds 才是当前方向——别用 wm size 推断当下是横是竖。`input tap` 点首页图标却进资讯、点卡片却跳导航，都是坐标基准错了而不是控件不可点。

### 20. 华为侧载 APK 卡在 `adb install`
不是 adb 或网络问题，是 EMUI 的「PC 工具安装」强制确认链（风险提示→勾风险→继续安装→锁屏密码）。后台 install 进程一直挂着时先 `dumpsys activity activities | grep mResumedActivity` 看是不是停在 packageinstaller / `coauthservice`，按 dump bounds 点过去、密码闸用 `input text <PIN>`，走完进程才返回 Success。`pm install` 同样过不了这道闸。新版本可能换包名，验证用 `pm list packages -f --user all`。详见 `references/device-maintenance.md`。

### 19. scrcpy 投屏后电脑键盘无法在设备上输入文字
**验证必须落到真实输入框**：scrcpy 进程存活、日志无 keyboard 报错只证明 HID 通道打通，不证明文字进了 App——定制 IME（华为百度输入法）会拒绝注入。所以 `--keyboard=uhid` 不是文字输入的解法，只解决「键盘事件发得出去」。判据是 `input tap` 进一个真实输入框、输入后 dump/OCR 读回内容。
- 原生/Gboard（MI8）：scrcpy 加 `--prefer-text`（走 `--keyboard=sdk`）即可。
- 华为/百度等定制 IME：装 ADBKeyboard 并用 `ADB_INPUT_B64` 广播输入，中文只能走 B64——`ADB_INPUT_TEXT` 对非 ASCII 静默失败（返回码仍是 0）。完整装法与启用步骤见 `references/app-ui-automation.md` 的输入框坑一节。
- 封装成 `~/pad-type "文字"`（自动 reconnect + 切 IME + B64 编码 + 广播）跨电脑复用，与 scrcpy 版本/键盘模式彻底解耦；本机与 Mac Pro 各放一份。
- 用完把默认 IME 切回原输入法：ADBKeyboard 是空 IME，用户自己在设备上手打会变差。

---

### 22. scrcpy 设备断线就退出（exit 2），不自动重连

日志出现 `WARN: Device disconnected` 后 scrcpy 结束（exit 2），`adb devices` 里 tcpip 条目可能仍是 `device`，但窗口已经关。不要凭 adb 状态判断“还连着”：先 `pgrep -fl scrcpy`，没有进程就用同一命令重启（带具体 `-s <transport>`）。需要长时间挂机/频繁断线才写重启循环（间隔 5–10 秒，带目标 transport，避免疯狂重连）；先查设备侧：重启、换网、睡眠都会让 tcpip transport 掉。

### 23. 中继端口被旧进程占住，重启/重连不生效

`~/pad-wireless.sh` 打印 started 但 `adb connect 127.0.0.1:15555` 仍 offline/失败、日志反复 `No route to host`：多半是旧 relay 进程没死还占着 15555，新实例绑定失败。先 `lsof -nP -iTCP:15555 -sTCP:LISTEN` 找到 PID → `kill <PID>` → 再 `bash ~/pad-wireless.sh` → 验证 `adb connect 127.0.0.1:15555` 后 `adb -s 127.0.0.1:15555 shell echo OK`。不要只重连、只 `adb kill-server`。

### 24. MI8 unauthorized + 无 mDNS + ping 不通 = 需要手机侧操作，不是网段问题

`adb devices` 显示 `d0b859af unauthorized`，`adb mdns services` 没有 `adb-d0b859af _adb._tcp`，`ping 192.168.8.204` 超时 → 手机可能关机、没开无线调试，或不在当前 Wi-Fi；USB 授权必须在手机上弹窗点「允许」，Mac 侧无法绕过。不要反复 `adb kill-server`/删 key 试（除非确认是旧 key 记住的拒绝）。让用户解锁手机、插 USB、点「允许」后再执行 `adb -s <USB> tcpip 5555` → `adb connect 192.168.8.204:5555` → 验证 `shell echo OK`；若手机已开无线调试但 IP 变，用 `adb mdns services` 或路由器 DHCP 列表找新 IP。

### 25. 上滑到安全锁屏后 screencap 返回空文件 = 系统在挡截图，不是 adb 坏了

华为 EMUI 上：杂志锁屏墙面（未上滑）`screencap -p` 能正常截图并可读屏（含通知预览）；一旦 `input swipe` 上滑进入人脸/PIN 安全界面，`screencap` 退出码非 0、`exec-out screencap -p` 输出 0 字节——这是安全界面挡截图，反复重试、换 `-p`/`exec-out` 都拿不到内容。判据：`dumpsys power` 显示 `mWakefulness=Awake` 且 adb shell 通，但截图为空 → 设备在安全锁屏上。处理：停下截图重试，请用户本人完成人脸/PIN 解锁一次（PIN 只在会话内存、绝不猜、绝不落盘）；解锁且进入目标 App 后截图即恢复。收尾未解锁时用 `KEYCODE_SLEEP` 还原熄屏。

### 26. 5555 端口在、能 ping、但 `adb devices` 仍是 unauthorized = 走 `adb pair` 配对，不是 USB 授权

与 24 节的区别：24 里设备可能关机/不在同一 Wi-Fi（无 mDNS、ping 不通）。本情形 `adb devices` 显示 `192.168.8.204:5555 unauthorized`、`nc -z 192.168.8.204 5555` 成功、ping 0 丢包 → 设备在线、adbd 在监听，只是手机侧没信任本机 `adbkey`（常见于重启、换电脑、或删过 `~/.android/adbkey` 后没重配对）。无线 transport 不会弹 USB 授权框，必须走配对流程。

修法（手机侧一次）：
1. 解锁 MI8 → 设置 → 开发者选项 → 无线调试 →「配对设备与配对码」（Android 11+；MIUI 同名）→ 屏幕显示 6 位码 + 配对端口（如 `192.168.8.204:41234`）
2. Mac：`adb pair 192.168.8.204:<pairport>` 输 6 位码 → 看到 "Successfully paired"
3. `adb connect 192.168.8.204:5555` → `adb devices` 应为 `device`（非 unauthorized）
4. 验证 `adb -s 192.168.8.204:5555 shell echo OK`

坑：配对端口只在弹出时有效，关掉/过期会失效（关了重新开）；`adb pair` 成功后不要再 `adb kill-server` 再 connect（transport 会掉，重 `adb connect` 即可）；部分 MIUI 配对后 5555 监听重启，连 5555 失败就重 `adb connect`。若手机提示"已配对"仍 unauthorized：删 `~/.android/adbkey*` 后走 24 节 USB 授权一次，再无线 `adb connect`。

## 微信小程序答题（八大员岗前培训）

华为平板微信小程序「89建设」里「专项练习」自动答题的完整配方（屏幕 OCR + 点击，`scripts/pad_quiz.py` = v3.1 Fast，实测 4.0–4.6s/题）、登录/空白页/选项字母漏识别、「提交」被题干误命中、选项点完必须等 0.30s 再提交、已答对的题别重答、v2→v3 提速（`~/bin_ocr_bbox` 0.35s/张 + 常驻 adb shell + 盲点固定 toggle (1463,239)）、以及无障碍读屏实测（dump 能读到但小程序卡「加载中…」→ 不可用，测完要回滚）见 `references/pad-quiz-miniprogram.md`。**全真模拟考试（无「显示答案」）** 有两条判题路线：`~/.hermes/scripts/pad_exam.py`（外调 LLM 判题/看图）或**知识模式**——我按题干/选项直接作答，`scripts/pad_know.py` 只负责按 OCR 文本定位选项、点选、点「下一题」并回读新页（不复用坐标）。知识模式不依赖 API、也不吃推理模型空 content，但**没有每题对错反馈**，只能交卷看分；案例题里要图/计算且页面给不出依据的小问才停。铁律：无答案页不要先问用户要不要继续，直接按知识点答。**案例分析题（4 小问、分多屏/长页，需滚屏 + 规范原文核对）：实测下一题会拦截未答小题——小题 4 没答时点「下一题」页号不变、根本换不到下一题，所以必须答满 1–4 再推进；分批答完还要确认没有新小题才点。**

### 全真模拟自动答题 v2（`pad_exam2.py`，2026-12-19 固化 + 自测 11/11）

v1（`pad_exam.py`）的死穴与 v2 修复：
- **结束误判**：靠"找不到下一题"判断卷尾，页面加载慢会误判。v2 点下一题后用题号 `N/74` 是否变化验证，变化不了重试 3 次，真撞再停。
- **OCR 漏选项**：渲染未完成，或 `~/bin_ocr_bbox_auto` 只抓到 C 那行 → `stable_ocr` 连续 3 张取字数最多，`ocr_best` 同时跑 auto 与旧版取字数多的那份。
- **解析失败**：`try_parse` = 原图 → 增强图 → 兜底（A-E 行位置补锚点，缺中间项用相邻中点；题干取题号行起），3 轮重试。
- **案例大题**：v1 把小题 3 当独立题、乱点 ABA。v2 整页识别 `1.-4.` 小题块，逐个答完再点下一题；长页**向上手势滚**（`swipe 800 2100 800 600`，方向写反会死循环在前 2 题）。
- **图片选项题**：DeepSeek 视觉返空时兜底 Gemini 3.1-flash-lite（GEMINI_API_KEY；本机 SSL 被拦需 `_create_unverified_context`）。实测用 Q40 图证两张截图跑 `ask_llm_img` → 返回 `C`。
- **防重置/防空转**：题号回退（>5 后变小）即中止；连续读不到题号 3 次中止。
- **案例页会重置整卷**：点案例页（71-74 这一段）的“下一题”会把卷子回到第 1 题、清掉此前已答（实测两次）。批量跑必须设上限卡在案例前（如 70/74）再交卷；别假设“一直跑到 74 题”能一把拿分，跑进案例页前先确认进度能留下来。
- **题号栏 OCR 会并掉斜杠**：`7/74` 可能整段变成 `7174`，正则要求 `/` 就会判“无题号”并中止——这是真会误杀的兜底从题干首个 `N.` 读题号（`stem_num`），题号栏只辅助，不要只凭题号栏失败就停。
- **外部进程必须设超时**：OCR 子进程不设 `timeout` 会整轮静默卡住（日志空、无输出、进程挂着），而且一般不报错。`ocr_best` 每次 20s 超时、超了就换下一个 bin；长循环里所有外部调用都要有上界。
- **考试时限**：全真模拟 2 小时，剩余 00:00:00 后无法加答、换页，交卷弹窗也可能关掉却不提交——跑 74 题前先看时间够不够（约 20–25 分钟含渲染等待），不够就先说明，不要硬跑。
- **滚动后题号栏滚出**：案例长页向下滚后顶部「N/74」没了，读不到题号会误判中止——先回顶（`swipe 800 600 800 2100`）重读，再决定中止。
- **考试中按返回键会登出小程序**（需微信扫码重登，无法自动）：答题/批改期间一律不按 back，想离开先交卷。

回归自测（不触碰平板，用存档截图）：`python3 ~/.hermes/scripts/test_pad_exam2.py` → **11/11 PASS**
覆盖：双 OCR 择优、兜底补 C 且在 B/D 之间、`parse_subs` 合成 4 小题→4 块、qnum 解析、Q1 题干无页头噪音、滚动方向 2 处、防空转阈值。
未覆盖：`stem_num`（题干“7.”兜底）与 v2 后台稳定性都没进自测；设备上 72-74 案例完整端到端也未做（需重开考试）。批量任务用 v1（`pad_exam.py`，已跑通 70 题并交卷）；v2 只前台冒烟/单测，后台曾整轮无输出卡住（根因未定）。

### A/B 验证答题脚本（对比"OCR 坐标点"vs"视觉模型给的点"）

用途：同一套判题只换"点哪儿"，测的是定位精度，不是知识。两套答案必须来自同一判题流程，否则对比失效。

1. 每题交替 A/B（奇偶），题量够大才可比；每题记录 qnum、mode、答案、点击坐标、验证文本，跑完按 mode 汇总命中数。
2. 每题先重截图（`adb exec-out screencap -p` 到固定路径），把**这一张**截图喂给视觉模型定位。禁用复用上一轮 OCR 留的截图：页面滚动/渲染后旧截图会把目标点偏 40–50 px，直接造成误触。
3. 验证点落点别用"整段 OCR 文本匹配"：OCR 行检测常只返回选项字母或截断文字，选项文字还会与题干重复，全都能误报/漏报。改成"取点击点 ±170 px 最近的一行，看那一行含不含选项前 2 字"；更可靠是比对点击前后该行区域的像素/选中标记变化。
4. 验证工具本身要先过已知正确样本：用 A 模式（坐标=OCR 锚点，必然正确）跑同一次验证，hit 应全 1；否则这套验证不能用来报准确率，别把 0 算成失败率。
5. 视觉 API 调用加 3 次重试 + 退避（SSL/连接 EOF 常见），失败回 OCR 坐标；所有子进程/HTTP 设超时（OCR 20s、HTTP 60s），否则长循环会整轮静默卡住（日志空、无报错）。

铁律：实验会真正答题、消耗题目；跑完要告诉用户当前题号，别默认继续交卷。脚本在 `~/.hermes/scripts/pad_ab.py`（依赖同目录 `pad_exam`/`pad_quiz`）。

视觉路由：`auxiliary.vision` 现 `provider: gemini, model: gemini-3.1-flash-lite`（此前 model='' 落到无额度的 gemini-3.6-flash，vision_analyze 直接 404）。

## 交管12123 学法减分

申请→审核→30分钟学习→20题考试→人脸认证→失败补考的完整自动化流程、刷题循环、看图题处理、抓拍应对见 `references/xfjf-exam.md`；解锁/等抓拍/等补考开考/等最终认证的事件驱动等待脚本见 `scripts/xfjf_wait.py`（配合 `terminal(background=True, notify=True)` 落地「长任务实时盯屏铁律」）。看图题视觉方案（免费VLM实测+题库API+像素兜底，含reasoning吃token/主题色污染等坑）见 `references/vision-solution-research.md`，秒答脚本 `scripts/xfjf_vision.py`。

## 验证步骤

### 验证 A — scrcpy 能显示手机画面

```bash
# 1. 确认设备已连接
adb devices -l
# 输出类似：d0b859af ... product:dipper model:MI_8

# 2. 启动 scrcpy
phone
# 或
scrcpy -s 192.168.8.204:5555 --always-on-top
```

**验证成功：** Mac 窗口显示手机画面，鼠标点击/键盘输入可控制手机。

### 验证 B — lamda 能连接

```bash
# 1. 确认 Shizuku 在手机上运行
adb shell "dumpsys activity services | grep shizuku"

# 2. 测试 lamda 连接
python3 -c "
import lamda
client = lamda.Client()
d = client.connect(host='192.168.8.204', port=5555, use_shizuku=True)
print('连接成功:', d.device_info())
d.shell('echo hello')
"
```

**验证成功：** 输出设备信息，`echo hello` 返回 `hello`。

### 验证 C — 无线调试持久化（有 root）

```bash
# 有 root 设备设置持久化
adb shell su -c "setprop persist.adb.tcp.port 5555"

# 重启验证
adb reboot
adb connect 192.168.8.204:5555
adb shell echo "无线调试持久化成功"
```

仅适用于有 root、且 ROM 的 init 对 `persist.adb.tcp.port` 有 property 触发的设备；华为 MRX-W29 无 root、又无原生无线调试开关，这条路走不通（判据见「无线调试重启持久化」）。

### 验证 D — 能不能操作这台设备（不投屏，Hermes 终端内可做）

用户问「能不能操作这个平板/手机」时用这条链实测，别只回一句「能」：

```bash
ADB=/Users/aimac/.local/bin/adb
D="-s <当前实际IP>:5555"
$ADB $D shell getprop ro.product.model
$ADB $D shell getprop ro.build.version.release
$ADB $D shell wm size
$ADB $D shell dumpsys battery | grep -i level
$ADB $D shell dumpsys activity activities | grep -E "mResumedActivity|topResumedActivity"
$ADB $D shell input keyevent KEYCODE_WAKEUP
sleep 1
$ADB $D shell dumpsys power | grep -m1 mWakefulness=   # Awake = 输入注入生效
$ADB $D shell screencap -p /sdcard/t.png
$ADB $D pull /sdcard/t.png /Users/aimac/.hermes/cache/scratch/t.png
file /Users/aimac/.hermes/cache/scratch/t.png          # 非空、尺寸与 wm size 一致
$ADB $D shell rm /sdcard/t.png
$ADB $D shell input keyevent KEYCODE_SLEEP             # 还原熄屏
$ADB $D shell dumpsys power | grep -m1 mWakefulness=   # Asleep
```

**验证成功**：读到机型/分辨率/电量，唤醒后 `mWakefulness=Awake`，截图文件非空且尺寸匹配。收尾把屏幕还原到操作前状态；不需要投屏时保持熄屏，符合用户后台无扰偏好。

---

## 快速命令速查

```bash
# 连接 MI 8
adb connect 192.168.8.204:5555 && phone

# 连接平板 MRX-W29（IP 动态读，见坑点 11；或 ~/scrcpy-phone 选 2 自动解析）
IP=$(/Users/aimac/.local/bin/adb devices -l | awk '/model:MRX_W29/ && $1 ~ /:[0-9]+$/ {print $1; exit}')
adb connect "$IP" && scrcpy -S -s "$IP" --always-on-top --window-title "MRX-W29"

# 查看已连接设备
adb devices -l

# 断开设备
adb disconnect 192.168.8.204:5555

# 重启 adb 服务
adb kill-server && adb start-server

# 截图保存到桌面
adb shell screencap /sdcard/screen.png && adb pull /sdcard/screen.png ~/Desktop/
```