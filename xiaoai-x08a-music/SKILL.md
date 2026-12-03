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

## 方案 B：xiaomusic 服务端推流播放（2026-12 实测通）

本地音乐库 → 后端推 URL → 音箱拉音频。项目 `hanxi/xiaomusic`（**已 ARCHIVED 停维**，X08A 在支持列表）。

### 安装（无 Docker 时用 venv + pip）

```bash
python3 -m venv ~/.xiaomusic-venv
~/.xiaomusic-venv/bin/pip install -U xiaomusic -i https://pypi.tuna.tsinghua.edu.cn/simple
mkdir -p ~/xiaomusic/music ~/xiaomusic/conf
# 首次必须让 --enable_config_example 在 cwd 生成 config-example.json，再据此写 conf/setting.json
cd ~/xiaomusic && ~/.xiaomusic-venv/bin/xiaomusic --port 8090 --hardware X08A --enable_config_example
```

### 启动命令（三个环境变量缺一不可）

```bash
cd ~/xiaomusic && \
export SSL_CERT_FILE="$HOME/.xiaomusic-venv/lib/python3.14/site-packages/certifi/cacert.pem" && \
export REQUESTS_CA_BUNDLE="$SSL_CERT_FILE" && \
export XIAOMUSIC_ENABLE_ANALYTICS=false && \
~/.xiaomusic-venv/bin/xiaomusic --port 8090 --hardware X08A --config ~/xiaomusic/conf/setting.json
```

### 四个必踩的坑

1. **X08A 不在 `NEED_USE_PLAY_MUSIC_API` 列表里**（列表有 X08C/X08E/X8F/X4B/LX05/OH2/OH2P/X6A，偏偏漏 X08A）→ 走旧播放接口 → 小米云报 `远程控制超时 code 3012`，指令全不生效。**必须在 setting.json 设 `use_music_api: true` 强制走 music API**。这是能出声的关键，改完立刻生效（`status=1` + position 递增）。
2. **Python 3.14 下 sentry-sdk 1.45.1 必崩**：`TypeError: cannot pickle 'FrameLocalsProxy' object`，崩在 `sentry_sdk/utils.py serialize_frame`。xiaomusic 在 `cli.py` 硬编码了 `sentry_sdk.init(dsn=…glitchtip.hanxi.cc)`。注释掉该初始化（顺便避免数据发往作者服务器）；`ignore_logger("miservice")` 用 try/except 包住。
3. **Python 3.14 缺 CA 证书**：不设 `SSL_CERT_FILE` 时报 `SSLCertVerificationError: unable to get local issuer certificate`，连不上 `api2.mina.mi.com` → 登录失败、设备列表为空（表现为 `device_list: []`，很容易误判成账号问题）。
4. **`public_port` 必须等于实际监听端口**：默认 58090 是 Docker 映射惯例，pip 直跑时要改成 8090，否则音箱按 `hostname:public_port` 拉音频连不到服务。

### 登录：密码登录已被小米封，只能扫码

```bash
# 账号密码走 miservice 会 KeyError: 'userId'（小米接口拒绝密码登录）
curl -s http://127.0.0.1:8090/api/get_qrcode        # 字段：qrcode_url / status_url / expire_seconds
# 有效期仅 120 秒；用 qrcode_url 生成图片给用户扫
~/.xiaomusic-venv/bin/python -c "import json,qrcode;d=json.load(open('qr.json'));qrcode.make(d['qrcode_url']).save('qr.png')"
```
扫完等 5–10 秒，`conf/auth.json` 出现 passToken/userId 即登录成功（不是 `.mi.token`）。

### 设备与播放验证

```bash
curl -s "http://127.0.0.1:8090/getsetting?need_device_list=true"   # 看 device_list 有无 X08A、取 miotDID
curl -s -X POST http://127.0.0.1:8090/cmd -H 'Content-Type: application/json' \
  -d '{"did":"<miotDID>","cmd":"播放本地歌曲<文件名不带扩展名>"}'
curl -s "http://127.0.0.1:8090/getplayerstatus?did=<did>"          # status=1 且 position 递增 = 真在播
```

设置页直链 `http://<ip>:8090/static/default/setting.html`（首页 `/` 只是主题选择页，没有设置入口）。

### 已知不稳定点

- **根因：设备 MQTT 长连接反复断，不是配置错**。`su 0 logcat | grep MqttConnectionClient` 会看到 `send Message failed! isCallbackConnected:false`，同时 `MICO.init: MqttMonitor mqtt onServiceDisconnected` 反复报；表现就是小米云总是回 `ubus ... {"msg":"远程控制超时","code":3012}`，播放指令送达率低，`getplayerstatus` 返回的是陈旧缓存（标题/进度卡在同一个旧值上）。TTS 偶尔成功就是那几次连接刚好通。
- X08A 只有 963MB RAM，开机后 `MiVpmService`（语音唤醒）常驻 60–77% CPU，可用内存跌到 20–45MB。已试无效：`dumpsys deviceidle whitelist` 加白名单、drop_caches、`am kill-all`、重启 MQTT 服务、恢复被删的 6 个系统 app。**这台机器的硬件余量是硬上限**，不要在这上面反复调参数。
- 设备自带小米音乐会抢播放：先 `POST /device/stop` 再推，仍会串台。
- wav 实测播不动（播放器界面开了但 `state=1` 不播）；`afconvert -f m4af -d aac x.wav x.m4a` 可转 m4a（macOS 自带，mp3 转不出来）。TTS 走 mp3 是可用的。
- 结论口径：在这台 X08A 上，xiaomusic 只能做到“通道打通 + 偶发成功”，不能当稳定播放器。对稳定性有要求时改用设备本地 MusicFree（方案 A），那个不依赖云端控制链路。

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
