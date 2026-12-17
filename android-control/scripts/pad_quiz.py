#!/usr/bin/env python3
"""华为平板 微信小程序「八大员岗前培训」类 专项练习自动答题（显示答案法）v3.1 Fast+。

用法:
    python3 scripts/pad_quiz.py [题数,默认5] [--dry] [--slow]
    环境: PAD_DEV=<adb序列号，默认 S8M6R20A27000680>

流程（每题，约 2 次 OCR，实测 4.0–4.6s/题）:
  1. 盲点右上角「显示答案」固定坐标 (1463,239) → OCR 读「正确答案：XX」+ 选项/提交坐标
  2. 点同一位置「答题模式」→ 批量点选项 → 等 0.30s → 点「提交」→ OCR 验「答对/答错」
  3. 点「下一题」

铁律:
  * 选项点完后必须等 ≥0.30s 再点「提交」——太快前端未记上选项 → 判错（单选最先暴露）。
  * 已答对的题不要重答（点「答题模式」重选会变判错）；已答错的题重答可纠正为对。
    所以启动时若页面停在「恭喜您答对了」结果页，直接点「下一题」跳过。
  * 按钮定位用整块精确匹配 find_exact（题干常含「提交」二字）。

依赖:
  ~/bin_ocr_bbox  —— swiftc -O ~/.hermes/scripts/_vision_ocr_bbox.swift -o ~/bin_ocr_bbox
                     （0.35s/张；不编译的话每次 swift 运行 1.6s）
  adb: /Users/aimac/.local/bin/adb；截图走 exec-out screencap -p
日志: ~/.hermes/cache/scratch/pad_quiz_log.jsonl
"""
import subprocess, time, json, re, os, sys, atexit

ADB = os.path.expanduser('~/.local/bin/adb')
DEV = os.environ.get('PAD_DEV', 'S8M6R20A27000680')
OCR_BIN = os.path.expanduser('~/bin_ocr_bbox')
OCR_SWIFT = os.path.expanduser('~/.hermes/scripts/_vision_ocr_bbox.swift')
SHOT = os.path.expanduser('~/.hermes/cache/scratch/pad_quiz_shot.png')
LOG = os.path.expanduser('~/.hermes/cache/scratch/pad_quiz_log.jsonl')

# 右上角「显示答案/答题模式」切换按钮中心（1600x2560 竖屏，多题实测固定）
TOGGLE_X, TOGGLE_Y = 1463, 239

# ---- waits (v3 tuned) ----
W_TOGGLE = 0.40     # 点显示答案后，等页面渲染（截图 0.7s 会再叠加）
W_MODE = 0.30       # 点答题模式后
W_GAP = 0.09        # 选项之间的间隔（批量 tap 内 sleep）
W_SUBMIT = 0.50     # 点提交后，等判定
W_NEXT = 0.50       # 点下一题后，等新题加载
W_PRE_SUBMIT = 0.30 # 最后一个选项到「提交」之间的必需间隔


# ------------------------- adb plumbing -------------------------

_SHELL = None


class _Shell:
    """常驻 adb shell，省掉每次 input tap 的进程启动开销 (~0.1s/次)."""
    def __init__(self):
        self.p = None
        self._start()

    def _start(self):
        self.p = subprocess.Popen([ADB, '-s', DEV, 'shell'], stdin=subprocess.PIPE,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def send(self, line):
        if self.p is None or self.p.poll() is not None:
            self._start()
        try:
            self.p.stdin.write((line + '\n').encode())
            self.p.stdin.flush()
        except Exception:
            self._start()
            self.p.stdin.write((line + '\n').encode())
            self.p.stdin.flush()

    def close(self):
        try:
            self.p.stdin.close()
            self.p.terminate()
        except Exception:
            pass


def shell():
    global _SHELL
    if _SHELL is None:
        _SHELL = _Shell()
        atexit.register(_SHELL.close)
    return _SHELL


def sh(cmd, timeout=40):
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout).stdout
    except subprocess.TimeoutExpired:
        return ''


def tap(x, y, wait=0.2):
    shell().send(f'input tap {int(x)} {int(y)}')
    time.sleep(wait)


def multi_tap(points, gap=W_GAP, wait=0.0, pre_last=0.0):
    """一条 shell 命令里串多个 tap；最后一个前多等 pre_last；末尾再等 wait。"""
    if not points:
        return
    parts = []
    for i, (x, y) in enumerate(points):
        if i:
            if i == len(points) - 1 and pre_last:
                parts.append(f'sleep {pre_last}')
            else:
                parts.append(f'sleep {gap}')
        parts.append(f'input tap {int(x)} {int(y)}')
    shell().send('; '.join(parts))
    if wait:
        time.sleep(wait)


def shot():
    with open(SHOT, 'wb') as f:
        subprocess.run([ADB, '-s', DEV, 'exec-out', 'screencap', '-p'],
                       stdout=f, timeout=30)
    return SHOT


def ocr_bin(path):
    out = subprocess.run([OCR_BIN, path], capture_output=True, text=True, timeout=60).stdout
    try:
        items = json.loads(out)
    except Exception:
        items = []
    for it in items:
        it['cx'] = it['x'] + it['w'] / 2
        it['cy'] = it['y'] + it['h'] / 2
    return items


def ocr():
    return ocr_bin(shot())


# ------------------------- parsing helpers -------------------------

def find(items, kw):
    for it in items:
        if kw in it['text']:
            return it
    return None


def find_exact(items, text):
    """整块文字完全等于 text（避免题干里含「提交」被当按钮）。"""
    for it in items:
        if it['text'].strip() == text:
            return it
    return None


def all_text(items):
    return ' | '.join(it['text'] for it in items)


def extract_answer(items):
    for it in items:
        t = it['text'].replace(' ', '').replace('\u3000', '')
        m = re.search(r'正确答案[：:]*([A-Ea-e]{1,5})', t)
        if m:
            return m.group(1).upper()
    for i, it in enumerate(items):
        if '正确答案' in it['text']:
            for j in range(i + 1, min(i + 4, len(items))):
                t = items[j]['text'].strip()
                if re.fullmatch(r'[A-Ea-e]{1,5}', t):
                    return t.upper()
    return None


def extract_judge_answer(items):
    for it in items:
        t = it['text'].replace(' ', '')
        m = re.search(r'正确答案[：:]*([对错正误√×]{1,4})', t)
        if m:
            return m.group(1)
    return None


def progress(items):
    """读题型标题里的当前题号：「单项选择题（13/488题）」→ (13, 488)。"""
    for it in items:
        t = it['text'].replace(' ', '')
        m = re.search(r'[（(]?\s*(\d+)\s*/\s*(\d+)\s*题?[）)]?', t)
        if m and ('题' in t):
            return int(m.group(1)), int(m.group(2)), t
    return None


def parse_options(items):
    """返回 {字母: (cx, cy)}；OCR 丢字母时按等间距插值补齐 A–E。"""
    submit = find_exact(items, '提交') or find_exact(items, '提 交')
    ymax = submit['cy'] if submit else 2100
    ymin = 300
    hdr = find(items, '题')
    if hdr:
        ymin = max(ymin, hdr['cy'])
    anchors = {}
    for it in items:
        s = it['text'].strip()
        m = re.match(r'^([A-E])(?![A-Za-z])', s)
        if not m:
            continue
        if not (ymin < it['cy'] < ymax):
            continue
        letter = m.group(1)
        if letter not in anchors:
            anchors[letter] = it['cy']
    opts = {k: (800, v) for k, v in anchors.items()}
    if not anchors:
        return opts
    idx = sorted(anchors)
    if len(idx) >= 2:
        diffs = [(ord(idx[i + 1]) - ord(idx[i]), anchors[idx[i + 1]] - anchors[idx[i]])
                 for i in range(len(idx) - 1)]
        pitches = sorted(d / n for n, d in diffs if n > 0)
        pitch = pitches[len(pitches) // 2] if pitches else 190.0
    else:
        pitch = 190.0
    if pitch <= 20 or pitch > 400:
        pitch = 190.0
    base_l, base_y = idx[0], anchors[idx[0]]
    for ch in 'ABCDE':
        if ch in opts:
            continue
        y = base_y + (ord(ch) - ord(base_l)) * pitch
        if ymin < y < ymax:
            opts[ch] = (800, y)
    return opts


def log(rec):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')


# ------------------------- main flow -------------------------

def do_question(dry=False, slow=False):
    """答一题（含点「下一题」）。Fast：盲点 toggle 再 OCR。"""
    items = None
    ans = None
    p0 = None
    if not slow:
        for _ in range(2):
            tap(TOGGLE_X, TOGGLE_Y, W_TOGGLE)
            items = ocr()
            p0 = progress(items)
            ans = extract_answer(items) or extract_judge_answer(items)
            if ans:
                break
    if not ans:
        items = items or ocr()
        p0 = progress(items)
        ans = extract_answer(items) or extract_judge_answer(items)
        if not ans:
            btn = find(items, '显示答案')
            if not btn:
                return {'status': 'no_display_btn', 'text': all_text(items)[:200]}
            tap(btn['cx'], btn['cy'], 0.55)
            items = ocr()
            ans = extract_answer(items) or extract_judge_answer(items)
    if not ans:
        return {'status': 'no_answer', 'text': all_text(items)[:200]}

    # 当前题已经是「答对了」结果页（上次手动修复后停在这里）→ 直接下一题，别重答（重答会判错）
    if '答对了' in all_text(items):
        pnow = progress(items)
        nb = find(items, '下一题')
        if nb:
            tap(nb['cx'], nb['cy'], W_NEXT)
        return {'status': 'ok', 'skipped': True, 'ans': ans, 'ans_raw': ans,
                'fb': '对', 'p0': pnow, 'p': pnow, 'opts': [],
                'next_clicked': bool(nb)}

    # 回到作答态（点同一位置「答题模式」）
    tb = find(items, '答题模式')
    if tb:
        tap(tb['cx'], tb['cy'], W_MODE)
    else:
        tap(TOGGLE_X, TOGGLE_Y, W_MODE)

    opts = parse_options(items)
    if not opts:
        return {'status': 'no_options', 'ans': ans, 'text': all_text(items)[:200]}

    if ans in ('对', '正确', '√'):
        letters = 'A' if 'A' in opts else ''
    elif ans in ('错', '错误', '×'):
        letters = 'B' if 'B' in opts else ''
    else:
        missing = [c for c in ans if c not in opts]
        if missing:
            time.sleep(0.3)
            opts.update(parse_options(ocr()))
        letters = ''.join(c for c in ans if c in opts)

    if not letters:
        return {'status': 'ans_not_in_opts', 'ans': ans, 'opts': list(opts)}
    if dry:
        return {'status': 'dry', 'ans': letters, 'ans_raw': ans, 'opts': sorted(opts)}

    sb = find_exact(items, '提交')
    if not sb:
        for _ in range(3):
            time.sleep(0.35)
            sb = find_exact(ocr(), '提交')
            if sb:
                break
    if not sb:
        return {'status': 'no_submit', 'ans': letters}

    # 选项 + 提交 一条命令批量下发（选项点完 → 0.30s → 提交）
    seq = [opts[c] for c in letters] + [(sb['cx'], sb['cy'])]
    multi_tap(seq, gap=W_GAP, wait=W_SUBMIT, pre_last=W_PRE_SUBMIT)

    items2 = ocr()
    feedback = '未知'
    if '答对了' in all_text(items2):
        feedback = '对'
    elif '答错' in all_text(items2):
        feedback = '错'
    p1 = progress(items2)

    nb = find(items2, '下一题')
    if nb:
        tap(nb['cx'], nb['cy'], W_NEXT)
    return {'status': 'ok', 'p0': p0, 'p': p1, 'ans': letters, 'ans_raw': ans,
            'opts': sorted(opts), 'fb': feedback, 'next_clicked': bool(nb)}


def main():
    argv = sys.argv[1:]
    dry = '--dry' in argv
    slow = '--slow' in argv
    args = [a for a in argv if not a.startswith('--')]
    n = int(args[0]) if args else 5
    last_p1 = None
    for i in range(n):
        t0 = time.time()
        r = do_question(dry=dry, slow=slow)
        r['sec'] = round(time.time() - t0, 1)
        log(r)
        print(json.dumps(r, ensure_ascii=False), flush=True)
        if r['status'] not in ('ok', 'dry'):
            break
        if r['status'] == 'ok' and r.get('fb') == '错':
            print('答错，停止', flush=True)
            break
        # 上一轮答到 p1，本轮首屏若还是这道题 → 下一题没点动
        if last_p1 and r.get('p0') and r['p0'][0] <= last_p1[0]:
            print('题号未前进，停止', flush=True)
            break
        if r.get('p'):
            last_p1 = r['p']
        time.sleep(0.05)


if __name__ == '__main__':
    main()
