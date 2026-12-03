---
name: xiaoai-x08a-music
description: 小爱音箱X08A装MusicFree免会员听歌。Use when 给小爱音箱/平板装音乐App或导入插件源
version: 1.0.0
author: Hermes Agent
license: MIT
tags: [xiaoai, x08a, musicfree, android, adb, music]
metadata:
  hermes:
    tags: [xiaoai, x08a, musicfree, adb]
    related_skills: [android-control]
required_commands: [adb]
---

# 小爱音箱 X08A — MusicFree 免会员听歌

小米小爱触屏音箱 Pro 8（X08A）刷机后装 MusicFree + 社区插件源，实现全网免费听歌（免登录、免会员）。影视类一律不装。

## When to Use

给小爱音箱 X08A（或同类 Android 平板/音箱）装音乐播放器、导入 MusicFree 插件源、验证能否真正出声。

---

## 设备事实（实测 2026-12）

| 项 | 值 |
|---|---|
| adb 标识 | `25416/A0WY75194`，model `X08A`，device `mi_x08a` |
| 系统 | Android 9（SDK 28），`mi_x08a-userdebug 9 PPR1.180610.011` |
| ABI | **armeabi-v7a（32 位！）** — 装 APK 必须选 v7a 或 universal，v8a 装了会闪退 |
| 屏幕 / 密度 | 1280x800，density 160（横屏，MusicFree 平板布局原生适配，不用改 DPI） |
| /data | 2.0G，可用约 1.5G |
| root | **有**，但 `su -c` 不认（老式 su）。正确写法 `adb shell "su 0 id"` → `uid=0(root)` |
| 输入法 | 仅 `com.sohu.inputmethod.sogou.tv/.SogouIME`（搜狗 TV 版） |
| 网络 | wlan0 走 192.168.8.x，能直连 raw.githubusercontent.com / cdn.jsdelivr.net |

---

## 安装 MusicFree（约 5 分钟）

```bash
ADB=/Users/aimac/.local/bin/adb
cd ~/.hermes/cache/scratch
# 1) 取最新版资产列表，选 armeabi-v7a
curl -s https://api.github.com/repos/maotoumao/MusicFree/releases/latest \
  | python3 -c "import json,sys;[print(a['name'],a['browser_download_url']) for a in json.load(sys.stdin)['assets']]"
# 2) 下载 + 校验（release 自带 SHA256SUMS.txt）
curl -L -o MusicFree-vX-armv7a.apk "<url>"
curl -sL <SHA256SUMS.txt url> | grep v7a
shasum -a 256 MusicFree-vX-armv7a.apk
# 3) 安装（10s 左右）
$ADB install -r -g MusicFree-vX-armv7a.apk
# 4) 包名确认（不是 com.nameislag！）
$ADB shell pm list packages -3 | grep musicfree   # → fun.upup.musicfree
$ADB shell monkey -p fun.upup.musicfree -c android.intent.category.LAUNCHER 1
```

---

## 导入插件源（核心，缺插件等于空壳）

MusicFree 本体没有音源，全是插件。**官方源只有 12 个且无主流中文平台**（Audiomack/Navidrome/YouTube/bilibili 等），必须用社区源。

| 源 | 订阅地址 | 插件数 | 备注 |
|---|---|---|---|
| qwerwhr（推荐） | `https://raw.githubusercontent.com/qwerwhr/musicfree-plugins/main/plugins.json` | 76 | 含 QQ音乐/云音乐/酷我/酷狗，插件文件走 jsdelivr CDN |
| hebijunge | `https://raw.githubusercontent.com/hebijunge/musicfree-plugins/main/plugins.json` | 56 | 带加速线 |
| 官方 maotoumao | `https://raw.githubusercontent.com/maotoumao/MusicFreePlugins/master/plugins.json` | 12 | 无主流中文平台，仅作补充 |

> 官方原地址 `musicfree-plugins.maotoumao.workers.dev/plugins.json` 国内 **HTTP 000 不通**，别用。

### UI 操作流程（adb 逐步）

```bash
ADB=/Users/aimac/.local/bin/adb
$ADB shell input tap 40 68          # 左上汉堡菜单
$ADB shell input tap 175 140        # 插件管理
$ADB shell input tap 1003 68        # 右上 + → 弹出"添加插件"
$ADB shell input tap 1088 107       # "从网络地址安装"
$ADB shell input tap 1070 113       # 聚焦输入框
$ADB shell input text "<订阅 json url>"
$ADB shell input keyevent 66        # ⚠️ 关键：ENTER 提交，不要 tap「确认」
```

提交后 15–25 秒陆续装完（76 个），插件管理页从"还没有安装任何插件"变成编号列表。**装完后重启一次 App 让插件生效更稳**。

---

## 验证真出声（必做，别只看 UI）

```bash
ADB=/Users/aimac/.local/bin/adb
$ADB shell dumpsys media_session | grep -E "state=|description="   # 取两次对比 position
$ADB shell dumpsys audio | grep -A2 STREAM_MUSIC | grep Muted      # Muted: false
$ADB shell dumpsys audio | grep "state:started" | tail -2            # USAGE_MEDIA/CONTENT_TYPE_MUSIC
```

**硬指标：`state=3`（PLAYING）且前后两次 position 递增**，例如 T1 position=4102 → T2（6 秒后）position=10106，即真的在播。`state=2` 是暂停，`buffered position` 很大但 state≠3 说明只缓冲没播。

实测有效的入口（不用打字）：主页 →「榜单」→ 顶部源标签选「QQ音乐」→ 热歌榜 → 全部播放·100 首。

---

## 坑点

### 1. 弹窗/工具栏的小按钮 `input tap` 点不动（本机最大坑）
「确认」「搜索」这类扁平按钮用 `input tap` 命中后**毫无反应**（同一坐标 dump 显示 bounds 正确），但**用 `input keyevent 66`（ENTER）立刻生效**。所有带输入框的提交动作统一走 ENTER；URL 弹窗、搜索框都适用。不要反复 tap 浪费时间。

### 2. uiautomator dump 时灵时不灵
界面刷新中/播放动画时会 `cat: /sdcard/x.xml: No such file or directory`。处理：重试 2–3 次；仍失败就 `screencap` + 视觉读界面，或 `dumpsys activity activities | grep mResumedActivity` 确认前台。

### 3. 包名是 `fun.upup.musicfree`
不是老版本流传的 `com.nameislag.musicfree`。`am start -n fun.upup.musicfree/.MainActivity` 是快捷拉起方式。

### 4. HOME 键弹「选择主屏幕应用」
设备同时有 `com.xiaomi.micolauncher`（MicoLauncher）和 `com.dangbei.tvlauncher`（当贝桌面），无默认 launcher。`input keyevent 3` 会弹选择框挡板，测试时用 `am start` 拉起 App，别按 HOME，也不要替用户设默认桌面。

### 5. 部分 VIP 歌会跳过
QQ音乐源热点榜里个别曲目（如林俊杰《愿与愁》）点了不播，队列自动切下一首（实测切到《慌啥子嘛》并正常播放）。属版权限制，不是安装失败。

### 6. 别按 back 退出 App
`input keyevent 4` 在 MusicFree 主页会直接退出到上一个 App（曾退到一个"发现新版本"更新弹窗）。要回主页用 `am start -n fun.upup.musicfree/.MainActivity`。

### 7. 中文搜索用设备自带搜狗输入法
`input text` 只支持 ASCII。中文搜索让用户自己在搜狗 TV 输入法里打，或走「榜单/推荐歌单」免打字入口。别为此装 ADBKeyboard（本机有搜狗够用）。
