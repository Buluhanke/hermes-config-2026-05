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
mkdir -p ~/xiaomusic/{music,conf}
```

**配置直接用模板写，不要用 `--enable_config_example` 绕**：`--config` 指向不存在的文件会 `FileNotFoundError` 直接退出；`--enable_config_example` 又要求文件先存在，两条都别扭。直接写 `conf/setting.json`（模板见 `templates/xiaomusic-setting.json`，已含全部修正项），xiaomusic 只覆盖文件里出现的键，其余走默认值，最小配置就够跑。

重装/换机时**一次性把所有修正项写进配置**，别重走一遍踩坑流程：`use_music_api: true`、`public_port` = 实际端口、`mi_did` 预填、`enable_analytics: false`，外加 sentry 补丁（见坑点 2）。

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

### ⚠️ 别开着 web 页面测播放 —— 它每秒发一次「刷新列表」会把音箱刷爆成忙音

页面在前台时会以 `did:web_device` 每秒发一轮 `POST /cmd {cmd:刷新列表}` + `/cmdstatus` + `/musiclist`。日志长这样：

```
docmd. did:web_device cmd:刷新列表      ← 每秒一条，连发
```

持续刷 Ubus 命令会让音箱进入忙状态、发出连续忙音（`dumpsys audio` 里 `piid:15` 的 `USAGE_ASSISTANCE_SONIFICATION` 反复 `state:started`），而且挤占本就紧张的云端控制通道。**验证播放一律走 API（`/cmd` + `/getplayerstatus`），用完就把页面标签关掉**；用户开着页面久坐后反馈「一直忙音」，先让他关页面 + 停服务，再判设备故障。

### 停服务与卸载（用户说「恢复回去」时）

1. 停服务：Hermes 里用 `process_manage` kill 对应 session；或按端口确认释放 —— `lsof -nP -iTCP:8090 -sTCP:LISTEN`（无输出 = 已释放）
2. 删安装：删除 `~/.xiaomusic-venv`（约 170MB）与 `~/xiaomusic` 两个目录
3. 设备侧不用回滚：登录态在 `conf/auth.json`（随目录一起没了），设备只是被推过指令

删完先 `cd ~` 再验证——shell 的 cwd 若还停在 `~/xiaomusic/music` 会报 `getcwd: cannot access parent directories`，那是 cwd 失效，不是删除失败。

### 最终能跑的配置组合（实测出声，照抄）

`~/xiaomusic/conf/setting.json` 关键项：

```json
{
  "music_path": "/Users/aimac/xiaomusic/music",
  "hostname": "http://<本机局域网IP>",
  "port": 8090,
  "public_port": 8090,
  "use_music_api": true,
  "continue_play": false,
  "get_duration_type": "ffprobe",
  "ffmpeg_location": "/opt/homebrew/bin",
  "enable_analytics": false,
  "disable_httpauth": true
}
```

四个缺一不可的点：`use_music_api=true`（X08A 接口）、`continue_play=false`（否则一首放完自动接设备自己的队列→串台）、**必装 ffmpeg/ffprobe**（无 ffprobe 时读不到时长→判定“资源无效”→自动跳过→串台，日志特征：`资源无效(获取时长为 0.0)，触发自动跳过`）、`public_port` 等于实际端口。

**开机自启（launchd）**：`~/Library/LaunchAgents/com.xiaomusic.server.plist`，`RunAtLoad` + `KeepAlive`，`EnvironmentVariables` 里必须带 `SSL_CERT_FILE` / `REQUESTS_CA_BUNDLE`（指向 venv 里 certifi 的 cacert.pem）和 `PATH` 含 `/opt/homebrew/bin`（否则找不到 ffprobe）。加载后日志会出现 `device_id_did={...}` 和 `.mi.token 文件加载成功`，说明登录态与设备自动就绪。

**下载歌到音乐库**（内置在线搜索需插件，直接用 yt-dlp 更省事）：

```bash
cd ~/xiaomusic/music
~/.xiaomusic-venv/bin/yt-dlp -f bestaudio --no-playlist -o "%(title).80s.%(ext)s" "bilisearch:纯音乐 钢琴"
# 下载后改成短中文名（语音点歌好识别），再 POST /api/music/refreshlist
```

B站下到的 m4a 常带 `unplayableCode`/`vip` 标记但实测仍可播，不必慌。

### 在线音源插件（配得通，但 Node runner 不加载——待解）

xiaomusic **不是流媒体聚合器**：`search_prefix: bilisearch:` 的“搜索歌曲”走 yt-dlp，本质是**先下到 `music/tmp/*.mp3` 再推给音箱**。要真正在线拉流必须靠 JS 插件（`plugins-config.json` 里 `music_free_info` 支持 MusicFree 插件 / LXServer）。

配插件源（参数名是 `source_url`，不是 `url`，写错报 `Missing 'search_url'`）：

```bash
curl -X POST http://127.0.0.1:8090/api/plugin-source/updateUrl -H 'Content-Type: application/json' \
  -d '{"source_url":"https://raw.githubusercontent.com/qwerwhr/musicfree-plugins/main/plugins.json"}'
curl -X POST http://127.0.0.1:8090/api/plugin-source/refresh    # 下到 conf/js_plugins/*.js
# 启用：改 plugins-config.json 的 music_free_info.enabled_plugins（写插件 name），然后重启
```

**实测卡点**：23 个 .js 都下载到位、`enabled_plugins` 写对了 21 个、Node v22 在跑 `js_plugin_runner.js`，但搜索时全部报 `Plugin <name> not found or not loaded`，`/api/js-plugins` 返回 `enabled: 0`。判断是 runner 的插件注册与 `enabled_plugins` 字段没搭上，不要再在这上面反复重启（**每次 kickstart 都会触发小米风控 `code 87001 验证码输入错误`，等 90 秒自动恢复**）。

要“免费在线随便听”就用设备本地的 MusicFree（方案 A，插件源已配好）；xiaomusic 的定位就定在**本地库 + 语音点歌**。

### 铁律：别频繁重启 xiaomusic 服务

连续 `launchctl kickstart -k` 会触发小米登录风控：日志出现 `code 87001 验证码输入错误` / `mi_account.login('micoapi') 返回: False`，此时设备列表为空、所有指令 `Did not exist`。**不要立刻重新扫码**，静置 90 秒后触发一次 `/getsetting?need_device_list=true`，日志会自己出现 `[AUTH-FRESH] 新 session login 结果: True` 并恢复两台设备。改配置尽量合并成一次重启。

### 已知不稳定点

- **根因：设备 MQTT 长连接反复断，不是配置错**。`su 0 logcat | grep MqttConnectionClient` 会看到 `send Message failed! isCallbackConnected:false`，同时 `MICO.init: MqttMonitor mqtt onServiceDisconnected` 反复报；表现就是小米云总是回 `ubus ... {"msg":"远程控制超时","code":3012}`，播放指令送达率低，`getplayerstatus` 返回的是陈旧缓存（标题/进度卡在同一个旧值上）。TTS 偶尔成功就是那几次连接刚好通。
- X08A 只有 963MB RAM，开机后 `MiVpmService`（语音唤醒）常驻 60–77% CPU，可用内存跌到 20–45MB。已试无效：`dumpsys deviceidle whitelist` 加白名单、drop_caches、`am kill-all`、重启 MQTT 服务、恢复被删的 6 个系统 app。**这台机器的硬件余量是硬上限**，不要在这上面反复调参数。
- 设备自带小米音乐会抢播放：先 `POST /device/stop` 再推，仍会串台。
- wav 实测播不动（播放器界面开了但 `state=1` 不播）；`afconvert -f m4af -d aac x.wav x.m4a` 可转 m4a（macOS 自带，mp3 转不出来）。TTS 走 mp3 是可用的。
- 结论口径：在这台 X08A 上，xiaomusic 只能做到“通道打通 + 偶发成功”，不能当稳定播放器。对稳定性有要求时改用设备本地 MusicFree（方案 A），那个不依赖云端控制链路。

## 系统精简：去儿童/教育推荐 + 删影视 app（2026-12 实测）

### 桌面上的儿童/教育图标不是装的应用
「教育」栏目里那些喜马拉雅儿童/贝乐虎/宝宝巴士/悟空拼音/**全是云端下发的推荐卡片**，点开才下载安装。`pm list packages -3` 里根本查不到它们，`pm list packages | grep -ciE 'ertong|babypanda|ximalaya|pinyin|kids'` 返回 0。

关掉推荐的三条路都试过，**只有换桌面有效**：

| 尝试 | 结果 |
|---|---|
| 改 `com.xiaomi.micolauncher_preferences.xml` | ❌ 无栏目开关（只有 `key_is_temp_child`、`KEY_MI_TV_VIP_STATUScom.gitv.xiaomiertong.vip` 等无关项）|
| 改 `blacklist.realm` | ❌ 那是**通话黑名单**（`CallBlackListRealmObject`/`blackListNum`），与内容无关 |
| hosts 屏蔽 `display.api.mina.mi.com`（桌面内容 API）| ❌ **桌面配置错乱**，整屏变成影视推荐（小猪佩奇/汪汪队/优酷/爱奇艺），必须回滚。别再用这招 |

**正解：ATV Launcher（无广告、无推荐、只有应用列表）**

```bash
curl -sL -o atv.apk https://atvlauncher.com/dl/atv-launcher.apk   # 9.1MB / v0.1.43 / Android 6+
adb install -r atv.apk
adb shell cmd package set-home-activity ca.dstudio.atvlauncher.pro/ca.dstudio.atvlauncher.screens.launcher.LauncherActivity
adb shell cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME  # 验证变成 atvlauncher
```

首次启动有欢迎页 → tap「暂时跳过」，再弹 Pro 试用 → 点确定关掉。免费版 14 天 Pro 后基础功能仍可用。
**当贝桌面不合适**：没儿童内容但满屏影视推荐，违反「影视完全不要」。

### 预装精简清单（`pm disable-user --user 0 <pkg>`，可随时 enable 恢复）

**安全批（12 个，禁用后小爱语音核心不受影响）**：

```
com.xiaoxun.xun                小寻（儿童手表 app）
com.ktcp.aiagent               腾讯 AI agent
com.miui.hybrid.soundbox       快应用框架
com.xiaomi.mico.gallery        相册
com.xiaomi.mico.feedback       反馈
com.mediatek.mtklogger         MTK 日志
com.mediatek.engineermode      MTK 工程模式
com.baidu.map.location         百度定位
com.xiaomi.mico.visual.algorithm  视觉算法
com.mediatek.duraspeed         MTK 加速
com.xiaomi.micovoip            语音通话
com.xiaomi.micooverrides       覆盖配置
```

禁用后验证语音仍活：`ps -A | grep -iE 'mico|xiaomi'` 应仍见 `com.xiaomi.micolauncher` + `:miot` + `:pushservice`，`dumpsys activity services com.xiaomi.micolauncher | grep -c ServiceRecord` 有 7 个。

**有功能影响，先问用户再动**：

| 包 | 体积 | 禁用后果 |
|---|---|---|
| `com.xiaomi.smarthome` 米家 | 78MB（最大）| 语音控智能家居失效 |
| `com.xiaomi.mico.appstore` 应用商店 | 10MB | 设备上不能装 app（adb 装仍可）|
| `com.sohu.inputmethod.sogou.tv` 搜狗输入法 | 10MB | 不能手动打字（语音/遥控不受影响）|

### 影视 app：设备只预装优酷一个

`pm list packages | grep -iE 'youku|iqiyi|qiyi|mango|hunan|cibn|kumi|video|cinema'` 只会命中 **`com.youku.iot`**（优酷）。爱奇艺、芒果TV、CIBN 酷喵**都没安装**——桌面见到的是云端推荐卡片。

```bash
adb shell pm uninstall com.youku.iot          # 彻底卸载，Success 后 pm list 查不到
adb shell ls -d /data/data/com.youku* /sdcard/Android/data/com.youku* 2>/dev/null  # 应无输出
```

`com.ktcp.aiagent`（腾讯 AI）不含影视内容，走 disable-user 即可。

### 刷机可行性（2026-12 调研结论：不建议刷）

| 来源 | 状态 |
|---|---|
| **xiaoai.app**（专业小爱刷机站）| Pro 8 仍在「开发中」，只有 LX04 完成（V20260913-24214-ssh-v7）|
| **小米官方 payload**（救砖）| ✅ 可下：新版 `cdn.cnbj1.fds.api.mi-img.com/xiaoqiang/rom/x08a/payload_1.4.122_e221c.bin`（659MB）/ 老版 `payload_inc_1.0.2_1.8.14_abdd5.bin`（368MB）|
| **CSDN/网盘改版包** | ⚠️ 来源不明、无校验、无版本说明，变砖/后门风险 |

设备本身 `mi_x08a-userdebug` + `adb root` 成功，**不需要刷任何第三方 ROM 就能精确删/禁预装**。A/B 双分区（boot_a/b、system_a/b、vendor_a/b、lk_a/b、tee_a/b、dtbo_a/b，`ro.build.ab_update=true`）能兜底，但改预装零风险、刷机有风险。

### 系统分区写入（改 hosts 等）

```bash
adb shell "cat /proc/mounts | grep ' / '"   # 显示 /dev/root / ext4 **ro**
adb remount                                  # → remount succeeded
adb shell "echo '0.0.0.0 xxx.com' >> /etc/hosts"   # 之后才写得进去
```

`/system` 不在 `/proc/mounts` 里，别去找；`mount -o rw,remount /system` 会报 `'/system' not in /proc/mounts`。直接 `adb remount`。
现有 hosts 已屏蔽影视域名：`display-aibox.v.mitvos.com`、`v.mitvos.com`、`ottimg.cdn.pandora.xiaomi.com`、`bss.tv.xiaomi.srv`、`pre.bss.tv.xiaomi.srv`、`sys.tv.mi.com`。

### 存储清理（实测 961MB → 500MB，省 461MB / 48%）

| 项目 | 路径 | 大小 |
|---|---|---|
| **被禁 app 的备份（回头看纯浪费）** | `/data/local/tmp/app_backup` | **214 MB** |
| MusicFree 音/图缓存 | `/data/data/fun.upup.musicfree/cache/*` | 75 MB（audio-v2 41MB + image_manager 29MB）|
| 影视 app 备份 | `/data/local/tmp/tv_backup` | 73 MB |
| 小爱桌面推荐缓存 | `/sdcard/Android/data/com.xiaomi.micolauncher/cache/*` | 47 MB |
| 下载的 APK | `/sdcard/Download/*.apk` | 30 MB |
| 临时 DEX | `/data/local/tmp/dalvik-cache` + `/oat` | 16 MB |
| 崩溃日志 | `/data/anr/dumptrace_*`、`/data/tombstones/*` | 8 MB |
| bugreports | `/sdcard/bugreports/*` | 6 MB |

**关键判断：`pm disable-user` 只禁用不卸载，APK 仍在原位置。** 验证方法：
```bash
adb shell pm path com.xiaomi.mico.appstore
# → package:/system/app/MicoAppStore/MicoAppStore.apk     ← 还在，`pm enable` 一条命令就回来
```
所以为禁用操作备份 APK 是多余的，直接删。

**不要删** `/data/dalvik-cache`（203MB）—— 删了下次启动自动重建，不省最终空间；但如果急需要空间做临时操作，它是最快的大块空间。

### 内存实测（963MB RAM 硬上限）

| 进程 | RSS | 能否动 |
|---|---|---|
| `com.xiaomi.micolauncher` | 166 MB | ❌ 语音服务 `:miot`/`:pushservice` 同包，禁了语音死 |
| `system_server` | 124 MB | ❌ 系统核心 |
| `ca.dstudio.atvlauncher.pro` | 120 MB | 当前桌面 |
| `com.android.systemui` | 114 MB | 系统界面 |
| `mico.settings` | 80 MB | 设置入口 |
| `zygote` | 79 MB | 进程母体 |
| `com.xiaomi.micovoip` | 78 MB | 已 disable-user 但系统仍拉起，`am force-stop` 无效 |
| 搜狗输入法 | 75 MB | 打字要用 |

**最大发现：三个 launcher 同时驻留 ≈ 398MB（全机 41%）**：micolauncher 165 + atvlauncher 120 + dangbei 113。禁用不用的当贝后立即省 138MB（RAM 54 + Swap 84）。`free -m` 里 `used` 含缓存，**真实可用看 `/proc/meminfo` 的 MemAvailable**（实测 409MB/963MB）。

### 按 HOME 回不到 ATV Launcher（fallbackhome 抢夺，必修）

现象：`cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME` 返回 atvlauncher，但真按 HOME / 屏幕底部上滑却进 `com.xiaomi.micolauncher`。

根因：`com.xiaomi.mico.fallbackhome`（备用桌面，`versionName=0.0.1`）在回桌面时介入。它**不在** `query-activities ... HOME` 返回的三个候选里（那三个是 micolauncher.Launcher / atvlauncher.LauncherActivity / com.android.provision.DefaultActivity），所以容易漏查。

```bash
adb shell pm disable-user --user 0 com.xiaomi.mico.fallbackhome
adb shell am force-stop com.xiaomi.micolauncher
adb shell input keyevent 3        # 验证
adb shell input swipe 640 790 640 400 200   # 底部上滑验证（1280x800）
```

实测 3 轮（上滑 + HOME）全部稳定落在 atvlauncher。

**X08A 进桌面的操作**：1280x800 触摸屏无导航栏（`navigation_mode` 与 `system_navigation_keys_enabled` 均 null），**回桌面 = 从屏幕底部向上滑**（坐标 `input swipe 640 790 640 400 200`）。
`com.xiaomi.micolauncher` 仍是 HOME 候选之一，**不能禁**（语音服务同包），fallbackhome 禁掉后它就不再自动抢。

### 爱奇艺自动重装：micolauncher 内置 IqiyiModelSetup（必修）

**现象**：`pm uninstall com.qiyi.video.speaker` 返回 Success，无残留，过一阵又出现。

**根因（logcat 实证）**：
```
I/MICO.init:  set up com.xiaomi.micolauncher.application.setup.IqiyiModelSetup
I/MICO.video: created video processor ...QiyiAppCommandProcessor for package com.qiyi.video.speaker
```
小爱桌面内置爱奇艺集成模块，**桌面启动时主动下载安装**爱奇艺音箱版。所以卸载会被反复装回。

**包名坑**：爱奇艺音箱版是 **`com.qiyi.video.speaker`**（不是 `com.iqiyi.video`）。用 `pm list packages | grep -iE 'iqiyi|qiyi'` 能查到，只搜 `com.iqiyi` 会漏。安装后 owner 是 `system`（不是 shell），目录 `/data/app/com.qiyi.video.speaker-XXX/`。

**解决：守护脚本 + launchd（保留语音，不禁 micolauncher）**

- 脚本：`~/.hermes/scripts/qiyi_guard.sh`（同时监控 `com.qiyi.video.speaker` 和 `com.iqiyi.video`）
- plist：`~/Library/LaunchAgents/com.hermes.qiyi-guard.plist`，`StartInterval=30`，`RunAtLoad=true`
- 日志超 200 行截断，设备离线时静默退出

```bash
launchctl list | grep qiyi                                      # → - 0 com.hermes.qiyi-guard
launchctl print gui/$(id -u)/com.hermes.qiyi-guard | grep runs   # 随 30 秒递增 = 在跑
cat ~/.hermes/logs/qiyi_guard.log                                # 只有真卸载时才有记录
```

**为何不直接禁 micolauncher**：它的 `:miot`/`:pushservice` 承载语音，禁了整个音箱变哑。守护脚本是唯一兼顾两者的做法。

### 彻底移除小爱桌面入口（保留语音能力）

小爱桌面的儿童/教育/影视栏目无法关，但可以**只禁它的 Launcher activity**（界面入口），服务全部保留。

```bash
adb root        # 必须 root，否则 SecurityException: Shell cannot change component state
adb shell pm disable --user 0 com.xiaomi.micolauncher/com.xiaomi.micolauncher.Launcher
# → Component {...} new state: disabled

adb shell input keyevent 3                    # HOME 键 → 直接进 atvlauncher ✓
adb shell am start -n com.xiaomi.micolauncher/.Launcher
# → Error: Activity class {...} does not exist   ✓ 入口已断
```

**保留不受影响的服务**（实测均在跑）：
- `com.xiaomi.micolauncher`（主进程）
- `com.xiaomi.micolauncher:miot`（MiotHostService，智能家居）
- `com.xiaomi.micolauncher:pushservice`
- `MiVpmService`（语音唤醒）
- AIVS 语音通道（日志可见 `EngineImpl: versionName=1.17.1` + `WSChannel:reset mWsClient` 属正常重连）

**恢复**：
```bash
adb shell pm enable com.xiaomi.micolauncher/com.xiaomi.micolauncher.Launcher
```

**排障提示**：禁 activity 后若语音无屏幕反馈属正常（语音走 AIVS 通道而非界面）；若用户反馈语音完全不响应，先 `pm enable` 恢复再查，不要先去改 hosts 或装东西。

### 纯净桌面：LtvLauncher（FLauncher 开源分支，推荐）

| 项 | 值 |
|---|---|
| 项目 | `leanbitlab-org/LtvLauncher`（fork 自 `osrosal/flauncher` → `gitlab.com/flauncher/flauncher`）|
| 许可 | **GPL-3.0**（无广告/无推荐/无内购/无遥测）|
| 包名 | **`com.leanbitlab.ltvL`**（注意末尾是大写 L，**不是** `me.efesser.flauncher`）|
| 版本 | v2026.11.28 |
| X08A 用哪个 | `LTvLauncher-armeabi-v7a-release.apk`（9MB，32位）|

```bash
curl -sL -o ltv.apk "https://github.com/leanbitlab-org/LtvLauncher/releases/download/v2026.11.28/LTvLauncher-armeabi-v7a-release.apk"
adb install -r ltv.apk
adb shell monkey -p com.leanbitlab.ltvL -c android.intent.category.LAUNCHER 1   # 首次拉起
adb shell cmd package set-home-activity com.leanbitlab.ltvL/com.leanbitlab.ltvL.MainActivity
```

界面：TV Apps / Non-TV Apps / Favorites 三类分区 + 时钟 + WiFi 状态，深色 OLED 友好，1280x800 横屏适配完美。

**与 ATV Launcher 对比**：ATV（`ca.dstudio.atvlauncher.pro`，atvlauncher.com/dl/atv-launcher.apk，9.1MB）闭源 + 14 天 Pro 试用（之后基础功能仍可用）；LtvLauncher 完全免费开源，真正“纯净”。两个可共存，Ltv 出问题就切回 ATV。

**避坑**：FLauncher 官方仓库 `urandom-org/FLauncher` 已 404；F-Droid 也无 `de.marmaro.krt.flauncher`。别在那两个地址上浪费时间。

### 存储清理实测（961MB → 241MB，省 720MB / 75%）

| 项目 | 大小 | 命令 |
|---|---|---|
| **dalvik-cache（最大单项）** | 236 MB | `rm -rf /data/dalvik-cache/*`（重启自动重建，会回升到 ~400MB，属正常）|
| 当贝市场 | 23 MB | `pm uninstall com.dangbeimarket` |
| 已禁用 app 的数据 | 29 MB | `rm -rf /data/data/<pkg>`（soundbox 14 + smarthome 13 + romupdate 1 + provision 1）|
| 小爱桌面缓存 | 22 MB | `rm -rf /sdcard/Android/data/com.xiaomi.micolauncher/{cache,files}/*` |
| **自动下载的 APK** | 10 MB | `rm -rf /sdcard/Download/*.apk`（ThirdPartyAppsSetup 偷偷下的当贝市场安装包）|
| anr 崩溃日志 | 9 MB | `rm -rf /data/anr/*` |
| 杂项日志 | 5 MB | `/sdcard/{wifiLogs,vpm,mipush,miio,dangbei*}/*` |
| 临时文件 | 16 MB | `/data/local/tmp/*`、`/cache/*` |

**防自动装应用**：`pm disable-user --user 0 com.xiaomi.mico.appstore`（关掉一个下载渠道，以后用 adb 装 app 即可）

**关键认知**：清已禁用 app 的 `/data/data` 数据**完全不影响功能**（app 本身已禁用），是最安全的腾空间手段。`/data/app` 里体积大的往往是用户自己装的（实测 MacroDeck 43MB、LtvLauncher 29MB、ATV 17MB）。

**不要反复清 dalvik-cache**：它会在重启后恢复到相近体积，反复清只会让每次开机 dexopt 变慢。

### 无线调试持久化（关机重启实测通过）

```bash
adb root                                        # 必须 root，否则 setprop 失败
adb shell setprop persist.adb.tcp.port 5555
adb shell getprop persist.adb.tcp.port          # → 5555
```

**实测 2026-12-03（真实关机验证）**：
```
20:57  设备 ping 100% 丢包（完全关机）
20:59  设备开机，未执行任何 adb tcpip 命令，adb connect 直接成功
20:59  uptime → up 2 min（证明真重启）
```

重启后核验：`persist.adb.tcp.port=5555` ✓、`netstat -tln | grep 5555` → `tcp6 :::5555 LISTEN` ✓、默认桌面 LtvLauncher ✓、pm disable-user 状态全部保留 ✓。

**重启后不要立即连**：WiFi 就绪 + adbd 初始化需 **60-90 秒**，期间报 `Connection refused` 属正常，轮询等待即可（实测 75 秒上线）。

```bash
# 推荐的等待方式
for i in $(seq 1 8); do ping -c1 -W1 192.168.8.113 >/dev/null 2>&1 && { adb connect 192.168.8.113:5555; break; }; sleep 15; done
```

**对比其他设备**：华为平板 MRX-W29（无 root）做不到——`adb tcpip` 只是运行时属性，重启即丢，原生无线调试被华为砍掉。X08A 有 root 才能用 persist 方案。

## 坑点

### 1. 弹窗/工具栏的小按钮 `input tap` 点不动（本机最大坑）
「确认」「搜索」这类扁平按钮用 `input tap` 命中后**毫无反应**（同一坐标 dump 显示 bounds 正确），但**用 `input keyevent 66`（ENTER）立刻生效**。所有带输入框的提交动作统一走 ENTER；URL 弹窗、搜索框都适用。不要反复 tap 浪费时间。

### 2. uiautomator dump 时灵时不灵
界面刷新中/播放动画时会 `cat: /sdcard/x.xml: No such file or directory`。处理：重试 2–3 次；仍失败就 `screencap` + 视觉读界面，或 `dumpsys activity activities | grep mResumedActivity` 确认前台。

### 3. 包名是 `fun.upup.musicfree`
不是老版本流传的 `com.nameislag.musicfree`。`am start -n fun.upup.musicfree/.MainActivity` 是快捷拉起方式。

### 4. HOME 键曾弹「选择主屏幕应用」
设备同时有 `com.xiaomi.micolauncher`（MicoLauncher）和 `com.dangbei.tvlauncher`（当贝桌面）。**已固定设 ATV Launcher 为默认桌面**（见「系统精简」章节），HOME 键不再弹选择框。测 App 仍优先用 `am start` 拉起，别按 HOME 打断播放。

### 5. 部分 VIP 歌会跳过
QQ音乐源热点榜里个别曲目（如林俊杰《愿与愁》）点了不播，队列自动切下一首（实测切到《慌啥子嘛》并正常播放）。属版权限制，不是安装失败。

### 6. 别按 back 退出 App
`input keyevent 4` 在 MusicFree 主页会直接退出到上一个 App（曾退到一个"发现新版本"更新弹窗）。要回主页用 `am start -n fun.upup.musicfree/.MainActivity`。

### 7. 中文搜索用设备自带搜狗输入法
`input text` 只支持 ASCII。中文搜索让用户自己在搜狗 TV 输入法里打，或走「榜单/推荐歌单」免打字入口。别为此装 ADBKeyboard（本机有搜狗够用）。
