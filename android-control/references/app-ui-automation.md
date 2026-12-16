# Android App 界面自动化（纯 adb，不抢焦点）

驱动一个不熟悉的 App（刷课时、答题、填表、办理业务）的固定循环。全程走无线 adb，不开投屏窗口，不干扰用户。

## 开始前必做：确认屏幕方向，坐标不跨会话复用

**每次点按前重新 dump 取 bounds，坐标不跨页面/跨方向复用。** `uiautomator dump` 的 `bounds` 是**当前方向**的真实像素，直接取中心即可；写死或缓存的坐标才会因页面加载、旋转、返回而失效。注意 `adb shell wm size` 只报物理尺寸、不随旋转变化，`screencap` PNG 与 dump bounds 才反映当前方向——别拿 wm size 推断当下横竖。
- 首页入口坐标会随页面内容漂移（例如多了「业务待办」卡片会把「学法减分」图标从 y≈876 推到 y≈1180）。**入口每次用 OCR 现定位**，不要记死某个 y；有「业务待办/参加学习教育」这类明确入口时优先走它。

## 每步循环：看 → 定位 → 点 → 复验

```bash
ADB=/Users/aimac/.local/bin/adb
W=192.168.8.204:5555

# 1. 看当前在哪个页面
$ADB -s $W shell 'dumpsys window | grep -m1 mCurrentFocus'

# 2. 读内容（两种用途不同，按需选）
$ADB -s $W shell screencap -p /sdcard/s.png && $ADB -s $W pull /sdcard/s.png /tmp/s.png
python3 ~/.hermes/scripts/baidu_ocr.py /tmp/s.png        # 这页是什么（文字）
$ADB -s $W shell 'uiautomator dump /sdcard/u.xml >/dev/null 2>&1; cat /sdcard/u.xml'   # 控件树

# 3. 从 dump 定位可点元素，拿 text / resource-id / bounds
$ADB -s $W shell 'grep -oE "text=\"[^\"]+\"[^>]*bounds=\"[^\"]+\"" /sdcard/u.xml | head -20'
$ADB -s $W shell 'grep -oE "resource-id=\"com\.[^\"]*\"" /sdcard/u.xml | head -30'

# 4. 点击：bounds="[x1,y1][x2,y2]" 取中心
$ADB -s $W shell 'input tap <cx> <cy>'

# 5. 复验页面真的变了
$ADB -s $W shell 'dumpsys window | grep -m1 mCurrentFocus'
```

**OCR 管「这页是什么」，dump 管「点哪里」**——这条只对原生控件页成立；H5/WebView 页 dump 拿不到任何文字和 bounds，坐标必须用切片 OCR 自己算（见下节）。`uiautomator dump` 输出的 `bounds` 是真实像素坐标，可直接喂 `input tap`，不需要按截图像素缩放——这是它比截图识别更适合点击的原因。

## H5 / WebView 页面（dump 只有 WebView 节点时）

政务、银行、交管类 App 的业务页常是内嵌 H5：前台 Activity 是 `*WebViewActivity`，`uiautomator dump` 只吐一个 `NAF="true"` 的 `android.webkit.WebView` 节点，没有任何子控件文字/bounds。此时别再 grep dump，改用截图 + 百度 OCR 切片自己算坐标。uiautomator2 的 `d(textContains=...)` 这类文本选择器打在 WebView 上会抛 `StackOverflowError`（递归遍历 Hybrid 树），同样别用——H5 页只有切片 OCR 这条路。

判据与截图：

```bash
$ADB $D shell "uiautomator dump /sdcard/u.xml >/dev/null 2>&1; grep -o 'NAF=\"true\"[^>]*WebView' /sdcard/u.xml"
$ADB $D shell screencap -p /sdcard/s.png && $ADB $D pull /sdcard/s.png /path/s.png
$ADB $D shell wm size    # 分辨率从这里取，别猜
```

坐标定位（先纵向切条定 y，再横向切块定 x）：

```python
from PIL import Image
import sys, os, time
sys.path.insert(0, os.path.expanduser('~/.hermes/scripts'))
from baidu_ocr import ocr
img = Image.open('/path/s.png')

def txt(box):
    img.crop(box).save('/path/_crop.png')
    return ' '.join(x['words'] for x in ocr('/path/_crop.png').get('words_result', []))

for y in range(0, 2560, 80):          # 纵向 80px 条带
    if '提交申请' in txt((0, y, 1600, min(y+80, 2560))):
        break
    time.sleep(0.3)
for x in range(0, 1600, 200):         # 横向 200px 块
    if '提交申请' in txt((x, y, min(x+200, 1600), y+80)):
        break
    time.sleep(0.3)
# 点块中心：input tap (x+100) (y+40)
```

- 百度 OCR 的 basic 接口只返回文字、不返回坐标，别指望它直接给 bounds；切片法就是坐标来源。
- 切条宽度取 80–120px：太宽把相邻行混进来，太窄文字被截断识别不出。
- 切片 OCR 逐次调用间隔 ~0.3s，避免限流返回空结果。
- 同页多个同名按钮（如两处「查看详情」）时记下所有命中的 y，按页面自上而下的步骤顺序判断点哪个；底部固定操作按钮通常在 y≈2400。
- 系统权限弹窗（如首次访问位置）是原生 `permissioncontroller` 控件，dump 正常可用，别用切片法。

## 微信小程序（AppBrandUI）答题：macOS Vision bbox OCR + 「显示答案」循环

**判据**：`mCurrentFocus` 是 `com.tencent.mm/...plugin.appbrand.ui.AppBrandUI00`。这类页 `uiautomator dump` 只吐一个 `(0,0)(0,0)` 的空节点（不报错、不报 WebView），**文字和坐标都只能从截图拿**。

**坐标源用 macOS Vision bbox，不用百度 OCR 切片**：`swift ~/.hermes/scripts/_vision_ocr_bbox.swift shot.png` 输出 JSON `[{text,x,y,w,h,conf}]`，全屏一次约 2 秒、带坐标、本地免费。`baidu_ocr.py` 的 basic 接口无坐标，切片法每条带一次 HTTP，一页要几十次——Vision bbox 一次就够。解析时 `cx=x+w/2, cy=y+h/2`。

**方案：不判题，直接读 App 自己的答案**（练习模式右上「显示答案」）：

1. 题目页（左上「单项选择题/多项选择题（1/197题）」）点右上「显示答案」→ 页面显示「正确答案：CDE」，选项高亮；若还没作答会同时打上「很遗憾，您答错了」（会记一次错，无害）。
2. 点右上同一位置的「答题模式」切回作答态（选项清空、「提交」按钮出现）。**在「显示答案」态直接点「下一题」无反应**——必须先点「答题模式」（或提交）脱离该态。
3. 按答案字母点对应选项（多选题连续 tap，间隔 0.25–0.35s）→ 点「提交」→ OCR 复验「恭喜您答对了！」/「答错了」并把进度从 `0/197` 变成 `1/197`。
4. 点底部「下一题」（实测 y≈2414/2466、x≈1200）→ 重新 OCR 确认题号前进（`（N/197题）`）。

**选项定位（OCR 文本形态不稳定）**：可能整行 `B 麻面`，也可能字母单独一块（`A`）+ 下一行文字。按字母点：取开头匹配 `^[A-E]` 的行，用它的 `cy` 当 y、x 固定 800（横跨选项条）→ `input tap 800 <cy>`。**只认题干行 y 以下、「提交」按钮 y 以上的字母行**，否则题干里的字母（如 `C30`）会被误当选项。「提交」/「下一题」/「显示答案」/「答题模式」四个按钮的坐标全部从本次 OCR 的 bbox 现取，不写死。

**可复用脚本**：`scripts/pad_quiz.py`（默认设备 `S8M6R20A27000680`，可用 `PAD_DEV=` 覆盖）。用法 `python3 ~/.hermes/scripts/pad_quiz.py 题数`，每题约 15 秒，日志写 `~/.hermes/cache/scratch/pad_quiz_log.jsonl`。状态不是 ok / 出现「错」/ 题号不前进就自动停，可接着再跑。大量题用 `terminal(background=true, notify=true, heartbeat=300)`。

**空白题页 = 没登录**：小程序会失效会话，此时「专项练习」页只剩题型标题 + `0/0`、题干空白、无选项。出路：点左上返回 → 「登录账号」页 → 点「微信登录」（平板微信已登,一扫不用扫）→ 直接回「八大员岗前培训—龙岩市建筑业协会」首页 → 点工种（土建质量员）→ 报名详情 → 入培训 → 学习中心 → 专项练习，题目才加载出来。先修登录再怀疑别的原因，别在空白页反复点下一题。

## 政务/交管类业务：提交 ≠ 可继续

- 这类业务（学法减分、补贴申领等）提交后常有服务端审核闸门，页面会写明「等待审核 / N 个工作日内告知」。审核没过就没有可点的下一步，别反复点入口，也别编造进度。
- 汇报时给出申请号、提交时间、页面原文状态和解锁条件；把「已提交」和「已办完」严格区分。
- 需要本人刷脸/实名认证才能继续的环节交还用户，不要试图绕过。
- 已知包名：交管12123 = `com.tmri.app.main`；学法减分业务页是内嵌 H5（前台 `*WebViewActivity`），按切片 OCR 法操作。

## 长时挂机学习（刷课时 / 累计时长）

- 计时前先锁屏幕常亮并记原值，结束后还原：`OLD=$(adb -s $D shell settings get system screen_off_timeout | tr -d '\r')` → `adb -s $D shell settings put system screen_off_timeout 2147483647` → 收尾 `settings put system screen_off_timeout "$OLD"`。
- 挂机不是「点完就等」：每 ~20s 一轮 `screencap → pull → baidu_ocr.py`，按 OCR 文本分支处理，否则会错过弹窗：
  - 「本次学习结束 / 学习时长X」→ 点弹窗「确定」→ 回选课页继续下一条；
  - 「人脸 / 抓拍 / 认证 / 比对 / 拍照」→ **立刻停循环并通知用户本人处理**，不代刷——学习页会写明「人脸比对未通过本次学习无效」；
  - 「需学习…已学习…」→ 记累计进度，判断是否够时长。
- 抓拍时机不定：**可能一进播放页就弹，也可能播几分钟后才弹**。从点开视频那一刻起就轮询覆盖整个视频时长，别因为刚开播没弹就判「本条无抓拍」，也别以为进播放页就等于安全。
- 用户刷脸通过后**立刻自己恢复轮询继续往下学**，不要再等用户发「继续」——用户默认你会在识别通过后自动接管剩余流程，停着等指令会被当成卡住。
- 人脸抓拍弹窗（成功/失败页）是**原生控件**，dump 正常可用（`com.tmri.app.main:id/dialog_ok_btn` / 「再试一次」），别对它用切片 OCR。
- **采集完成 ≠ 比对通过**：`SilentLivenessActivity` 退出只代表摄像头采集结束，必须再读一次页面文字——若出现「人脸比对不通过，剩余 N 次」说明后端比对失败且有次数上限，再失败会作废本次学习/考试。
- **不替用户抢点「再试一次」**：用户不在摄像头前时点击就是消耗一次比对机会。停手→报进度和剩余次数→喊用户就位→等用户回话确认→再点。用户没回应就一直停着。
- 「已达到当前课件最大学习时长，请重新打开课件学习」→ 该视频已计满，**重复播放不再累计**。换未学过的卡片；零头用短视频补。
- **自动播下一条前必须等到终态**（「本次学习结束」或「已学习X分钟」数字增长），不能用固定短 sleep 连点卡片：以 6 秒间隔连点多个卡片，视频根本没真正播放，时长一分不涨还把卡片列表点光。循环用 `case` 匹配终态再推进，没到终态就继续 sleep 轮询。
- 视频卡片列表：**时长文字的 x 坐标不等于可点区域**，点时长标签常选中隔壁卡片。点下去后立刻 OCR 播放页标题+时长核对，不对就返回点相邻卡片的封面/标题区。
- 判定页面用 `dumpsys activity activities | grep mResumedActivity` 看 `XfjfStudySelectDocActivity`（选课）/ `XfjfStudyVideoLearningActivity`（播放）/ `SilentLivenessActivity`（抓拍）/ `XfjfExamOverviewActivity`（考完跳转），比每轮 OCR 便宜。
- 政务 H5 状态有缓存：审核通过后旧页仍显示「等待审核」。**返回上一级再进一次**刷新，别在缓存页上判定「还没通过」。
- 长时挂机（几十分钟）别在 `execute_code` 里跑超过 5 分钟的轮询循环——会触发 5 分钟超时、内核状态丢失。用 `terminal(background=true)` 起一个 bash 脚本，把分支结果追加写日志文件，主会话用 `sleep N; cat 日志` 分段查；脚本里 `dumpsys activity` + `uiautomator dump` 判状态，遇抓拍写标记并 `exit`，主会话读标记后喊用户。这样进度可恢复、也不占主会话超时预算。

## 视频/课件播放页（小程序 H5 内）

播放页是 WebView 里的视频 + 章节列表，dump 只有一个 WebView 节点，控件和进度都只能从截图读。下面这些「点一下就播」的假设不成立，必须按判据来。

### 连接与屏幕
- 无线 offline 且 `adb devices` 里没有 USB 序列号时，让用户插一条 USB 再连；物理插线只能用户做，别用扫网段/反复 `connect` 代替。拿到序列号后所有命令加 `-s <序列号>`（序列号比 DHCP IP 稳定）。
- 长时播放前锁屏常亮：`adb -s <D> shell svc power stayon true`（或把 `screen_off_timeout` 设最大，见上文「长时挂机学习」），收尾还原。熄屏会让无线 adb 断，视频也可能暂停。

### 播放与暂停的判据
- **OCR 文本不能当播放信号**：静态 slide 可能持续几十秒到几分钟不变，paused 也一样。判据是两次截图的「视频区」像素 diff（本页约 y 340–1390）：持续 >0 视为在播；连续 2 轮 ≈0 视为停。
- **视频区中心 tap 不是播放/暂停控制**（实测无效）。恢复播放点当前章节行右侧的「播放」按钮；该按钮在章节行右侧，y 取该行 OCR 得到的中心。
- 点「学习课程」/课程入口进课件时，可能回到更早的片段或停在首章；进了播放页后必须点当前正在播的那一章的「播放」，不要以为进页即播。

### 进度阅读
- 章节列表里的「视频学习进度」会显示旧值（章节切换、返回前不更新），不能据此判断「当前在哪/有没有进」。真进度看「课程列表」里该课程的百分比，但要回到课程列表才刷新。
- 所以：播放中不要 back 去查进度——会暂停/回退；要看总进度就接受一次中断，回列表看百分比后立刻回播放页点当前章「播放」续上。
- 章节/课件可能自动下一条；看到标题/内容切换就不要再手点下一条，避免重复播放。只在停住时用「播放」恢复。

### 其他
- 播放页的「1/1.5/2 倍速」行可能只是静态展示、点不反应（实测多个坐标点均无变化）；不要依赖它省时间，按 1x 估算。
- 长任务监控用 `terminal(background=true)` 轮询：优先做截图 diff（便宜、不烧 OCR），只有 diff≈0 才 OCR 看弹窗/进度；轮询里禁止 back/切应用/打开其他页面。
- 用户明确说「别到处开」时，播放开始后任何导航都是破坏操作：不回不切不开别的页，只有 diff 判停并点当前章「播放」两件事。

## 原生考试页答题（学法减分考试等）

考试页是原生 Activity，dump 直接可读，别逐题走截图 OCR：

- 题干在 `text="N、..."`（`tv_sttg`），题型在 `tv_sttx`（单选题 / 多选题 / 判断题），题号格 `tv_index`，下一题 `btn_next`。
- 选项文本是 `text="A：..."` / `B：` / `C：` / `D：`，虽 `clickable="false"`，点 bounds 中心有效。判断题选项是 `text="Y：正确"` / `text="N：错误"`——按「正确/错误」grep 会漏，要匹配 `Y：`/`N：`。
- 判断题「Y：正确 / N：错误」的上下顺序**每题会变**（同一场里既出现 Y 在上 N 在下，也出现 N 在上 Y 在下），每次都从当前 dump 的 bounds 现算坐标，绝不记「正确在上方」这种固定位置。
- 用 Python 正则取选项坐标比 grep 稳：`re.findall(r'text="([ABCD][：:][^"]+)"[^>]*bounds="(\[[^\]]+\]\[[^\]]+\])"', xml)`，bounds 四数取中心即 `input tap` 坐标；判断题把 `[ABCD]` 换成 `[YN]`。
- **别靠 dump 里的 `selected="true"` 判断选项是否点上**：学法减分考试页选项读回来恒为 `selected="false"`（多选点完 A/B/C 后仍是 false），照它判断会以为全没选、白费时间。信 `bounds` 中心点击即可；真要核对就截图看选项前的勾选符号。翻页后重新读题号，别假设还停在同一题。
- 每题有倒计时（约 44–60s），别在单题上耗到超时；考试期间同样把 `screen_off_timeout` 设为最大，结束还原。
- **用户催速度时把整个答题循环压成一次工具调用**：一条 shell 里串完「点答案 → 点下一题 → dump 下一题」，Python 正则直接解析返回的 XML：
  ```bash
  adb shell "input tap X Y; sleep 0.35; input tap 800 2428; sleep 1.5; uiautomator dump /sdcard/e.xml >/dev/null 2>&1; cat /sdcard/e.xml"
  ```
  多选题在同一条 shell 里连续 tap 多个坐标（间隔 0.35s）再一次翻页。每题拆成「dump→判断→点击→翻页」多次工具调用的往返延迟会被用户当成卡住（原话「答题速度太慢，要快速点」）。判断答案仍由 agent 当场做，只是把 IO 合并。
- 结果页（考试不通过/通过）按钮**先 dump 找 bounds 再点**，别猜底部 y≈2440 盲点——结果页直接盲点会误触发「立即补考」，跳过错题回顾就开下一场。
- 交卷后错 3 题即不通过（90 分及格），补考次数与有效期有限：报告结果时给出剩余补考次数和时限，别急着自动再点。
- 考试内也会随机人脸抓拍：页面文字「系统将在3秒后进行人脸抓拍，请正对摄像头」是内嵌提示，真正识别弹窗是 `SilentLivenessActivity`。流程同挂机学习——停手、报进度、喊用户本人刷脸，通过后点「再试一次」重开识别。
- **看图题交还用户**：信号灯颜色、路口标线、事故情形这类题，OCR 只能读文字、读不出图中颜色/标线，不要蒙答案。默认分工报题号和题干原文，用户给答案后代点。文字题才由 agent 作答。

## 引导页 / 开屏页

首次启动常见 `androidx.viewpager.widget.ViewPager` + 一张 `ImageView`，**没有任何可点按钮**。左滑翻页直到出现启动按钮：

```bash
$ADB -s $W shell 'input swipe 900 1100 150 1100 400'   # 1080x2248 上左滑
```

最后一页 dump 里会出现 `text="立即体验"`（或「开始使用 / 进入」）的 `TextView`，点其 bounds 中心。

## 登录墙

登录页 dump 出 `et_account` / `et_pwd` / `btn_login` 这类控件时：

1. 先看有没有免密通道（「更多登录方式」「国家网络身份认证快捷登录」等），有则告诉用户可走这条。
2. **不主动索要密码**。停在这里，让用户自己决定怎么给。
3. **用户主动把自己的账号密码发给你、并明确要求你填**时，直接 `input text` 填进去——这是他自己设备的凭据，他有权这么要求。填完即忘：不写记忆、不写文件、不在后续回复里复述密码值。不要反复回「我不能收密码」，用户已经授权这个动作了。
4. 用户自报登录成功后，用 `mCurrentFocus` 确认已离开 `LoginActivity`，再接管后续自动化。

密码值永远不落盘；但「代填」这个动作在用户明确授权下是可以做的。

## 输入框坑（代价最高的一类）

- **`input text` 只吃 ASCII**：中文、顿号 `、`、「」等非 ASCII 字符会被**静默丢弃**，命令返回码仍是 0。密码含中文标点时必须换方案，不要当成「输进去了」直接点登录——每次失败都在消耗账号的重试次数。
- **ADBKeyboard 完整落地（定制 IME 下唯一可靠的电脑输入路径）**：
  1. 下 `senzhk/ADBKeyBoard` release 的 APK，`adb -s <设备> install -g adbkey.apk`——普通 `install` 在华为上报 `INSTALL_FAILED_ABORTED: User rejected permissions`，`-g` 授予运行时权限才成功。
  2. 启用：华为禁止 shell 改组件状态（`pm enable` 报 `SecurityException: Shell cannot change component state`）。必须 `am start -a android.settings.INPUT_METHOD_SETTINGS`，在「可用虚拟键盘」页点目标 IME 的 Switch，并在「注意」确认弹窗点「确定」。`ime list -s -a`（带 `-a`）能列出已装但未启用的项。
  3. 切换：`adb -s <设备> shell ime set com.android.adbkeyboard/.AdbIME`。
  4. 输入：先 `input tap` 让输入框拿焦点，再 `adb shell am broadcast -a ADB_INPUT_B64 --es msg <base64>`。**中文必须 B64；`ADB_INPUT_TEXT` 只处理 ASCII，中文会静默失败**——发中文后 OCR 读回输入框无内容，改用 B64 则读到正确文字。
  5. 封装 `~/pad-type "文字"`（自动 reconnect → 检查/切 IME → base64 编码 → 发广播），每台要控制的电脑各放一份，与 scrcpy 版本/键盘模式解耦。
  6. 验证闭环：输入后 `screencap` + 百度 OCR 读回输入框文字；dump 常读不到 EditText 实际值，截图 OCR 更可靠。
  7. 用完提醒用户把默认 IME 切回：ADBKeyboard 是空 IME，用户手动打字体验会变差。
- **清空输入框**：删除键要写成完整命令链 `input keyevent 67; input keyevent 67; ...`。写成 `input keyevent 67 67` 会把 `67` 当独立命令执行（`67: inaccessible or not found`），输入框实际没清，残留会和新内容拼在一起。
- **`uiautomator dump` 读不到 EditText 的实际内容**（`password="true"` 的框尤其只给空属性）。要确认填了几位，截图 + 百度 OCR 数圆点。
- 定位输入框后先 `input tap` 拿焦点，再 `input text`；跳光标到末尾用 `input keyevent 123`（MOVE_END）。
- **键盘弹起会把整个对话框上移，输入框坐标随之改变**：弹窗未聚焦时输入框可能在 y≈1184，点下去软键盘弹出后同一输入框跑到 y≈400。点完之后不要沿用旧坐标填第二个框——重新 `uiautomator dump` 取当前 bounds。这会造成「文字串进上一个框」或「点了没反应」，看起来像输入法坏了，其实是坐标失效。
- **长 ASCII URL 的输入**：ADBKeyboard 的 `ADB_INPUT_TEXT` 广播在定制 App 的 EditText 上可能只落地前缀（长 URL 截成 `https://gh`）。把默认 IME 切回系统自带输入法后用 `input text '<完整URL>'`，再 dump 读回全文核对；不要因为广播返回码 0 就认为填完整了。

## 重试次数与认证冷却

- 登录页会明示重试上限（如「连续输错 5 次后账号将被锁定，还可重试 N 次」）。**看到 N 在减少就停下**：不要在没确认字符真的输完整的情况下连试。
- 刷脸/实名认证走服务端，失败提示「身份认证失败，请稍后重试」意味着进入**冷却期**，密集重试会延长锁定。正确做法：隔一段时间再试，或改走「国家网络身份认证快捷登录」这条独立通道。
- 刷脸环节必须本人完成（摄像头前的人脸），自动化到这一步就该交还用户，不要试图绕过。

## 前台与系统弹窗：先确认在哪个 App，再点

- `am start <activity>` 可能交付给当前顶层实例，或弹系统「打开方式/Open with」选择器；此时它没打开目标页，截图里看到的往往是后台应用（浏览器/桌面）。判据是 `dumpsys window | grep -m1 mCurrentFocus`，不是命令返回 `Started` 或截图里有内容。
- 选择器上用 OCR 列选项（`baidu_ocr.py` 全图或切片），按文本找目标；点完立刻重读 `mCurrentFocus` 并截图确认标题/页签变了。点错会落到后台应用，表现为“点了没反应/回到别的 App”，不要连补点。
- 小程序/WebView 任务不要靠猜组件名 `am start` 强开；优先让用户在设备上把页面带到前台，或用 recents 卡片 OCR 定位后点；点命中后仍要 `mCurrentFocus` 复验。反复 `am start`/BACK 会在弹窗和后台页间来回，浪费时间且可能误触。
- 任务涉及用户必须完成的物理/UI 动作（授权、付款、实名、摄像头）时，停下交还，不要用选择器/后台页绕过。

## 单步验证与回退

- 每点一次都复验 `mCurrentFocus`；没变化说明坐标偏了或控件不可点。
- 优先选 `clickable="true"` 的节点；容器类 `clickable="false"` 点了无效，往上找最近的可点父节点。
- App 进程消失（被 MIUI 清掉）时用 `monkey -p <pkg> -c android.intent.category.LAUNCHER 1` 重新拉起，输出 `Events injected: 1` 即成功。
- 结果靠内容确认，不靠命令回显：读回界面文字/控件 label 才是证据。
- 收尾清理设备临时文件：`rm -f /sdcard/u.xml /sdcard/s.png`。
