#!/usr/bin/env python3
"""知识模式答题：python3 pad_know.py A C D

无「显示答案」的页（全真模拟/考试）用我判题、脚本只执行：按 OCR 文本定位选项 -> 点选 ->
点「下一题」 -> 回读新页并打印题号。不用固定坐标（滚动/换题后坐标漂移），找不到就 MISS 停，
不盲点。没有每题对错反馈，验证方式是「题号是否前进」，不是「答对了」

用法: python3 pad_know.py A C D
"""
import os, re, sys, time

sys.path.insert(0, os.path.expanduser('~/.hermes/scripts'))
import pad_quiz as pq


def find_option(items, letter):
    """返回选项行中心。支持 'A 建筑施工图' 一行，和 'A' + 文字分列两类。"""
    cands = [i for i in items if (i.get('text') or '').strip() == letter]
    if not cands:
        cands = [i for i in items if (i.get('text') or '').strip().startswith(letter + ' ')]
    if not cands:
        return None
    # 取最下面的：题干里可能出现同字母，选项行靠下
    return max(cands, key=lambda i: i['y'])


def main():
    letters = [a.upper() for a in sys.argv[1:] if a.isalpha()]
    if not letters:
        print('用法: python3 pad_know.py A C D')
        return
    it = pq.ocr()
    print('Q:', pq.all_text(it)[-120:], flush=True)
    seq = []
    for L in letters:
        c = find_option(it, L)
        if not c:
            print('MISS', L, flush=True)
            return
        seq.append((c['cx'], c['cy']))
    pq.multi_tap(seq, gap=0.3, wait=0.5, pre_last=0.25)
    time.sleep(0.4)
    nb = pq.find(pq.ocr(), '下一题')
    if not nb:
        print('NO_NEXT', flush=True)
        return
    pq.tap(nb['cx'], nb['cy'], 1.2)
    time.sleep(1.8)
    txt = pq.all_text(pq.ocr())
    print('NEXT:', txt[:400], flush=True)
    m = re.findall(r'(\d{1,3})/(\d+)', txt)
    if m:
        print('progress:', m[-1], flush=True)


if __name__ == '__main__':
    main()
