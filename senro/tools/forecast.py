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

# ---------- 再出題の予想（古い回まで含めた hazard モデル） ----------
HI = load("data/history.json") if (ROOT / "data/history.json").exists() else {"exams": [], "families": []}
EXTRA = load("data/extra.json") if (ROOT / "data/extra.json").exists() else {"exams": []}
ALL = [e["id"] for e in HI["exams"]] + seq                      # 古い回 → 収録10回（22回）
P = {e: i for i, e in enumerate(ALL)}; NA = len(ALL)
exk = lambda k: k.split(":")[0]
units = [f"{e['id']}:{u}" for e in HI["exams"] for u in e["units"]] + list(parts)
par = {k: k for k in units}
def F(k):
    while par[k] != k: par[k] = par[par[k]]; k = par[k]
    return k
for g in HI["families"]:
    for k in g[1:]: par[F(k)] = F(g[0])
FAM = collections.defaultdict(list)
for k in units: FAM[F(k)].append(k)
FAM = {r: sorted(ks, key=lambda k: P[exk(k)]) for r, ks in FAM.items()}
FIDX = {r: sorted({P[exk(k)] for k in ks}) for r, ks in FAM.items()}
FOF = {k: r for r, ks in FAM.items() for k in ks}
H_START = P.get("h30-1", 0)   # それより前は「初出」に見える問題が多い（さらに古い回が手元に無い）ので数えない
bucket = lambda L, n: (min(L, 10), min(n, 3))

def hazard(T):
    """T より前の回だけで、(前回からの回数, それまでの出題回数) ごとの再出題率を数える"""
    opp = collections.Counter(); hit = collections.Counter()
    for r, idx in FIDX.items():
        for t in range(H_START, T):
            prev = [i for i in idx if i < t]
            if not prev: continue
            b = bucket(t - prev[-1], len(prev)); opp[b] += 1; hit[b] += t in idx
    def h(L, n, prior=10.0):
        pr = 0.04 if 4 <= L <= 8 else 0.005
        b = bucket(L, n); return (hit[b] + pr * prior) / (opp[b] + prior)
    return h, opp, hit

def fam_probs(T):
    h, _, _ = hazard(T)
    out = {}
    for r, idx in FIDX.items():
        prev = [i for i in idx if i < T]
        if prev: out[r] = (h(T - prev[-1], len(prev)), T - prev[-1], len(prev))
    return out

# 検証：R6-1〜R8-1 の各回を、それより前の回だけで予想して答え合わせ
bt = {"rounds": 0, "rep": 0, "top100": 0, "top150": 0, "cands": 0, "from": None, "to": None}
for e in [x for x in seq if P[x] >= P.get("r06-1", NA)]:
    T = P[e]; fp = fam_probs(T)
    rank = sorted(fp, key=lambda r: -fp[r][0])
    actual = {r for r in fp if T in FIDX[r]}
    bt["rounds"] += 1; bt["rep"] += len(actual)
    bt["top100"] += len(actual & set(rank[:100])); bt["top150"] += len(actual & set(rank[:150])); bt["cands"] += len(rank)
    bt["from"] = bt["from"] or e; bt["to"] = e
h_next, opp, hit = hazard(NA)
FP = fam_probs(NA)
expected = sum(p for p, _, _ in FP.values())
lag_rate = {L: [sum(hit[(L, n)] for n in (1, 2, 3)), sum(opp[(L, n)] for n in (1, 2, 3))] for L in range(1, 11)}
label_of = {e["id"]: e["label"] for e in HI["exams"] + man["exams"]}
short = lambda e: re.sub(r"令和(\d+)年度 第(\d)回", r"R\1-\2", re.sub(r"平成(\d+)年度 第(\d)回", r"H\1-\2", label_of.get(e, e))).replace("令和元年度 第2回", "R1-2")

def rep_prob(k):
    """小問 k が属する同じ問題グループの次回出題確率と根拠。最新の収録版でない古い版は半分に割り引く"""
    r = FOF.get(k)
    if r not in FP: return 0.0, None
    p, lag, n = FP[r]
    solv = [x for x in FAM[r] if exk(x) in seq or x in EXTRA_KEYS]
    p_k = p if (solv and solv[-1] == k) else p * 0.5
    last = exk(FAM[r][-1])
    return p_k, (lag, n, last)

EXTRA_KEYS = {u["key"] for e in EXTRA["exams"] for u in e["parts"]} if EXTRA["exams"] else set()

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
    pk, info_r = rep_prob(k)
    s += 2.0 * pk
    if info_r and info_r[1] >= 2 and pk >= 0.05:
        lag, n, last = info_r
        why.insert(0, f"{lag}回前（{short(last)}）に出題・過去{n}回" + ("・再出題が多い間隔" if 4 <= lag <= 8 else ""))
    elif info_r and pk >= 0.05:
        why.insert(0, f"{info_r[0]}回前に出題" + ("・再出題が多い間隔" if 4 <= info_r[0] <= 8 else ""))
    if not why: why.append(f"出題 {t['count']}/{N}回")
    out[k] = dict(s=round(s, 3), why=why, n=v["n"])
    if info_r and pk >= 0.05: out[k]["rp"] = round(pk, 3)  # 再出題の見込み（直前パック用）

total = sum(v["n"] for v in out.values()); acc = 0
for k in sorted(out, key=lambda k: -out[k]["s"]):
    frac = acc / total; acc += out[k]["n"]
    out[k]["star"] = 3 if frac < 0.25 else 2 if frac < 0.60 else 1
for v in out.values(): del v["n"]
(ROOT / "data/forecast.json").write_text(json.dumps(
    {"schema": 1, "nextRound": int(next_round), "parts": {k: out[k] for k in out},
     "repeat": {"expected": round(expected, 1), "backtest": bt, "lagRate": lag_rate, "exams": NA,
                "from": short(ALL[0]), "lastRepeats": {short(e): sum(1 for r in FIDX if P[e] in FIDX[r] and FIDX[r][0] < P[e]) for e in seq[-5:]}}},
    ensure_ascii=False, indent=0), encoding="utf-8")
print(f"wrote data/forecast.json ({len(out)} parts, next round 第{next_round}回)")
print(f"repeat: expected {expected:.1f} next; backtest {bt}")
print("lag rate:", {L: f"{a}/{b}" for L, (a, b) in lag_rate.items()})
# 収録外の候補：次回確率が高く、解ける版が収録10回に無いグループ
cand = sorted([(FP[r][0], r) for r in FP if not any(exk(x) in seq for x in FAM[r])], reverse=True)
print("extra candidates (p, members):")
for p, r in cand[:25]: print(f"  {p:.3f}", FAM[r], "(収録済)" if any(x in EXTRA_KEYS for x in FAM[r]) else "")
