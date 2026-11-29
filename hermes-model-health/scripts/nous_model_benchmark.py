#!/usr/bin/env python3
"""轻量实时 A/B：对比若干 Nous 免费模型的客观题正确率与延迟。不改任何 Hermes 配置。

用法：在 hermes-agent repo 根目录运行 `python3 ~/.hermes/skills/hermes-model-health/scripts/nous_model_benchmark.py`。
模型列表与题目在顶部改；结果落盘到 scratch 的 JSON，逐条含 answer/sec/ok/err。
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
import ssl
import certifi
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, "/Users/aimac/.hermes/hermes-agent")
from hermes_cli.auth import resolve_nous_access_token  # noqa: E402

MODELS = [
    "tencent/hy4-flash:free",
    "stepfun/step-3.7-flash:free",
    "upstage/solar-mini4:free",
]
API = "https://inference-api.nousresearch.com/v1/chat/completions"
SSL_CTX = ssl.create_default_context(cafile=certifi.where())

TESTS = [
    {"id": "m1", "q": "计算 17×23 + 45÷9 的结果。只输出最终数字，不要解释。",
     "check": lambda a: "396" in re.sub(r"[^0-9]", "", a)},
    {"id": "m2", "q": "前提：所有 A 都是 B；有些 B 是 C。结论：有些 A 一定是 C。是否必然成立？只回答「成立」或「不成立」。",
     "check": lambda a: "不成立" in a and not a.strip().startswith("成立")},
    {"id": "m3", "q": "Python 中 [x*x for x in range(6) if x%2==1] 的结果是什么？只输出列表。",
     "check": lambda a: re.sub(r"\s", "", a).find("[1,9,25]") >= 0},
    {"id": "m4", "q": "数这句话里有几个「的」字：「我的书是你的，他的书是我的。」只输出数字。",
     "check": lambda a: "4" in re.sub(r"[^0-9]", "", a)},
    {"id": "m5", "q": "只输出两个汉字：蓝色。不要任何解释、标点或多余字符。",
     "check": lambda a: a.strip() == "蓝色"},
    {"id": "m6", "q": "鸡兔同笼：共 35 个头，94 只脚。鸡有几只？只输出数字。",
     "check": lambda a: "23" in re.sub(r"[^0-9]", "", a)},
    {"id": "m7", "q": "把 3, 1, 4, 1, 5, 9, 2, 6 从大到小排列，只输出逗号分隔的数字。",
     "check": lambda a: re.sub(r"\s", "", a).startswith("9,6,5,4,3,2,1,1")},
    {"id": "m8", "q": "地球到月球的平均距离大约多少公里？只输出一个整数。",
     "check": lambda a: (lambda mm: bool(mm) and 370000 <= int(mm.group()) <= 400000)(re.search(r"\d{6}", a))},
    {"id": "m9", "q": "只输出合法 JSON 对象，含键 name（值 test）和 count（值 3），不要代码块。",
     "check": lambda a: (lambda o: o.get("name") == "test" and o.get("count") == 3)(json.loads(a.strip().strip("`json"))) if a.strip() else False},
    {"id": "m10", "q": "农夫带狼、羊、白菜过河，船一次只能带一样；他不在时狼吃羊、羊吃白菜。第一步必须带什么？只输出一个词。",
     "check": lambda a: a.strip() == "羊"},
    {"id": "h1", "q": "甲水管 6 小时注满水池，乙水管 4 小时注满。两管同时开，几小时注满？只输出数字或分数。",
     "check": lambda a: "2.4" in a or "12/5" in a.replace(" ", "") or "\\frac{12}{5}" in a},
    {"id": "h2", "q": "命题：如果下雨，那么地面湿。现在观察到地面湿。能否必然推出「下雨了」？只回答「能」或「不能」。",
     "check": lambda a: a.strip().startswith("不能")},
    {"id": "h3", "q": "Python 执行 sorted(['b','aa','c'], key=len) 的结果是什么？只输出列表。",
     "check": lambda a: re.sub(r"[\s'\"\[\]]", "", a) == "b,c,aa"},
    {"id": "h4", "q": "抛两枚公平硬币，已知至少有一枚是正面。两枚都是正面的概率是多少？只输出分数。",
     "check": lambda a: "1/3" in a.replace(" ", "")},
    {"id": "h5", "q": "句子「小明告诉小华他的钱包丢了。」中，「他的」指代不明。仅凭这句话能否确定是谁丢了钱包？只回答「小明」「小华」或「无法确定」。",
     "check": lambda a: a.strip() == "无法确定"},
    {"id": "h6", "q": "某商品先涨价 20%，再降价 20%。最终价格是原价的百分之几？只输出数字（不带 % 号）。",
     "check": lambda a: "96" in re.sub(r"[^0-9.]", "", a)},
    {"id": "h7", "q": "三个盒子标签写着「苹果」「橘子」「混合」，全部贴错。从标「混合」盒取出一个水果是苹果。标「橘子」盒里装什么？只回答「苹果」「橘子」或「混合」。",
     "check": lambda a: a.strip() == "混合"},
    {"id": "h8", "q": "只输出 JSON 数组（不要代码块），内容为 2、4、6、8、10 各自的平方，升序。",
     "check": lambda a: json.loads(a.strip()) == [4, 16, 36, 64, 100]},
]

TOKEN = resolve_nous_access_token()


def call(model, test):
    payload = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": test["q"]}],
        "temperature": 0,
        "max_tokens": 1024,
    }).encode()
    last = ""
    for wait in (0, 5, 10, 20, 40):
        if wait:
            time.sleep(wait)
        t0 = time.time()
        try:
            req = urllib.request.Request(API, data=payload, headers={
                "Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=90, context=SSL_CTX) as r:
                data = json.loads(r.read())
            ans = (data["choices"][0]["message"]["content"] or "").strip()
            if not ans:
                last = "empty content (finish=%s)" % data["choices"][0].get("finish_reason")
                continue
            return {"model": model, "id": test["id"], "answer": ans,
                    "sec": round(time.time() - t0, 2),
                    "ok": bool(test["check"](ans)), "err": ""}
        except urllib.error.HTTPError as e:
            last = "HTTP " + str(e.code) + " " + e.read()[:160].decode("utf-8", "ignore")
            if e.code != 429 and e.code < 500:
                break
        except Exception as e:
            last = repr(e)[:200]
    return {"model": model, "id": test["id"], "answer": "", "sec": 0, "ok": False, "err": last}


results = []
for i, test in enumerate(TESTS):
    with ThreadPoolExecutor(max_workers=len(MODELS)) as ex:
        batch = list(ex.map(lambda m: call(m, test), MODELS))
    results.extend(batch)
    print("Q%02d %-3s " % (i + 1, test["id"]) + " | ".join(
        "%s=%s(%.1fs)" % (r["model"].split("/")[0], "OK" if r["ok"] else "FAIL", r["sec"])
        for r in batch), flush=True)
    time.sleep(2)

out = "/Users/aimac/.hermes/cache/scratch/model_benchmark_result.json"
with open(out, "w") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print("\nSAVED=", out)
for m in MODELS:
    rs = [r for r in results if r["model"] == m]
    secs = [r["sec"] for r in rs if not r["err"]]
    print("%-28s %2d/%d  avg=%.1fs  errors=%d" % (
        m, sum(r["ok"] for r in rs), len(rs),
        sum(secs) / len(secs) if secs else 0, sum(bool(r["err"]) for r in rs)))
