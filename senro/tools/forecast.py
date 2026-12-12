"""出題予想（小問ごと）を計算して data/forecast.json に書き出す。

使い方: python3 senro/tools/forecast.py   （リポジトリのどこから実行してもよい）
問題データ（data/*.json）や themes.json を変えたら実行し直す。

スコア = テーマの出題割合 + 区分（◎/△）加点 + 次回と同じ回区分（第1回/第2回）への偏り
       + 問題番号の定番 + 同じテーマの別の回でくり返し出た語句・文
予想度 3/2/1 = 解答数で重み付けしたスコア順位の 上位25% / 次の35% / 残り。
"""
import json, re, difflib, collections, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
man = load("data/exams.json"); TH = load("data/themes.json")
seq = [e["id"] for e in reversed(man["exams"]) if e.get("file")]  # 古い回 → 新しい回
N = len(seq)
m = re.search(r"第(\d)回", man.get("nextExam", {}).get("label", ""))
next_round = m.group(1) if m else "2"

parts = {}  # key -> dict
for ex in seq:
    d = load(f"data/{ex}.json")
    for q in d["questions"]:
        for p in q["parts"]:
            k = f"{ex}:{q['no']}-{p['no']}"
            txt = p.get("text", "")
            opts = p.get("options")
            words = []
            if isinstance(opts, list) and "{" in txt:
                for it in p["items"]:
                    o = it.get("options") or opts
                    if isinstance(o, list): words.append(o[it["answer"] - 1])
            lines = [re.sub(r"\s", "", re.sub(r"^[①-⑳ＡＢＣ][\s　]*", "", l.strip())) for l in txt.split("\n")]
            lines = [l for l in lines if len(l) > 25 and not l.startswith("[[img")]
            parts[k] = dict(ex=ex, slot=(q["no"], p["no"]), th=TH["parts"][k], n=len(p["items"]), words=words, lines=lines)

def jsround(x):
    """JS の Math.round と同じ丸め（0.5 は切り上げ）。Python の round(2.5)=2 とずれないように。"""
    return int(x + 0.5)

# テーマごとの集計（JS の themeStats と同じ区分判定）
by_th = collections.defaultdict(list)
for k, v in parts.items(): by_th[v["th"]].append(k)
info = {}
for t, ks in by_th.items():
    hits = [any(parts[k]["ex"] == ex for k in ks) for ex in seq]
    count = sum(hits); last = max(i for i, h in enumerate(hits) if h); gap = N - last
    avg = jsround(N / count) if count else N
    tier = ("every" if count >= -(-N * 7 // 10) else
            "due" if count >= -(-N * 4 // 10) and max(3, avg) <= gap <= 2 * avg else "other")
    a = sum(1 for ex, h in zip(seq, hits) if h and ex.endswith("-" + next_round))
    b = count - a
    slots = collections.Counter(parts[k]["slot"] for k in ks)
    slot, sc = slots.most_common(1)[0]
    info[t] = dict(count=count, tier=tier, a=a, b=b, slot=slot if sc >= 5 else None)

def repeated(k):
    v = parts[k]
    for k2 in by_th[v["th"]]:
        v2 = parts[k2]
        if v2["ex"] == v["ex"]: continue
        if set(v["words"]) & set(v2["words"]): return True
        for l in v["lines"]:
            if any(difflib.SequenceMatcher(None, l, l2).ratio() > 0.75 for l2 in v2["lines"]): return True
    return False

out = {}
for k, v in parts.items():
    t = info[v["th"]]; why = []; s = t["count"] / N
    if t["tier"] == "every": s += 0.15; why.append("◎ほぼ毎回")
    elif t["tier"] == "due": s += 0.10; why.append("△ご無沙汰")
    s += 0.6 * ((t["a"] + 1) / (t["a"] + t["b"] + 2) - 0.5)
    if t["a"] - t["b"] >= 2: why.append(f"第{next_round}回に多い")
    elif t["b"] - t["a"] >= 2: why.append(f"第{next_round}回は少なめ")
    if t["slot"]: s += 0.15; why.append(f"問{t['slot'][0]}({t['slot'][1]})の定番")
    if repeated(k): s += 0.10; why.append("くり返し出る語句・文")
    if not why: why.append(f"出題 {t['count']}/{N}回")
    out[k] = dict(s=round(s, 3), why=why, n=v["n"])

total = sum(v["n"] for v in out.values()); acc = 0
for k in sorted(out, key=lambda k: -out[k]["s"]):
    frac = acc / total; acc += out[k]["n"]
    out[k]["star"] = 3 if frac < 0.25 else 2 if frac < 0.60 else 1
for v in out.values(): del v["n"]
(ROOT / "data/forecast.json").write_text(json.dumps(
    {"schema": 1, "nextRound": int(next_round), "parts": {k: out[k] for k in parts}},
    ensure_ascii=False, indent=0), encoding="utf-8")
print(f"wrote data/forecast.json ({len(out)} parts, next round 第{next_round}回)")
