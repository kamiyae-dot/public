"""電気通信システムドリル：次回の出題予想を計算し data/forecast.json に書き出す。

使い方: python3 system/tools/forecast.py [--compare]
  先に tools/history.py（古い回との突き合わせ → data/history.json）を実行しておく。
  問題データ・themes.json・history.json・extra.json を変えたら実行し直す。
  --compare を付けると、22回で予想した場合と直近10回だけで予想した場合を過去の回で検証して比べる。

■ 22回分（H27-1〜R8-1）の分析で分かったこと
  1. 試験はほぼ過去問の使い回し：R3-2 以降は毎回 20問中 14〜18問が過去問の再出題。ほぼ全部が同じ問題番号。
  2. 再出題は「前回出てから 5〜12回後」：直近4回に出た問題はほとんど出ない。13回以上出ていない問題も出ない。
  3. 使い回しは繰り返される：2回・3回出た問題も、5〜8回後にまた出る（前回から5〜6回後で 15〜29%）。
  4. 収録10回だけを見ると「新作」に見える問題（毎回約半分）も、大半は H27〜R3-1 の問題だった。
■ 予想の方法（hazard モデル）
  ・同じ問題のグループごとに「次回そのまま出る確率」= h(前回からの回数, これまでの出題回数)。
    h は「予想する回より前の回だけ」から数える（検証でも未来の情報を使わない）。少ない件数は事前分布で平滑化。
  ・位置ごとの再出題の確率 = その位置の候補の確率の合計（上限 0.95）。残りは新作として、その位置で出たテーマの頻度で割り振る。
  ・小問の予想スコア s = 同じ問題が出る確率 + 0.1 ×（その問題のテーマがどこかの位置に出る確率）。
    予想度3/2/1 = スコア順位の上位25% / 次の35% / 残り。
  ・収録外の古い回の問題のうち、各位置の上位5候補に入り確率が EXTRA_P 以上のものは data/extra.json に収録して解けるようにする
    （実行すると、まだ収録していない該当問題を表示する）。
■ 検証：R6-1〜R8-1 の各回を、それより前の回だけで予想して答え合わせ。
"""
import json, re, collections, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
man = load("data/exams.json"); TH = load("data/themes.json"); HI = load("data/history.json")
EXTRA = load("data/extra.json") if (ROOT / "data/extra.json").exists() else {"exams": []}
drill = [e["id"] for e in reversed(man["exams"]) if e.get("file")]          # 収録10回（古い → 新しい）
seq = [e["id"] for e in HI["exams"]] + drill                                 # 22回
N = len(seq); pos = {e: i for i, e in enumerate(seq)}; D0 = pos[drill[0]]
m = re.search(r"第(\d)回", man.get("nextExam", {}).get("label", "")); next_round = m.group(1) if m else "2"
P = dict(TH["parts"])                                                       # 小問 → テーマ（収録外の追加分も含む）
ex = lambda k: k.split(":")[0]
slot = lambda k: int(k.split(":")[1].split("-")[0])
SLOTS = list(range(1, 21))
EXTRA_KEYS = {f"{e['id']}:{q['no']}-1" for e in EXTRA["exams"] for q in e["questions"]}
SOLVABLE = lambda k: ex(k) in drill or k in EXTRA_KEYS

# 同じ問題のグループ：history.json（古い回を含む）＋ themes.json の similar（収録10回どうし）＋ 単独
par = {}
def F(k):
    par.setdefault(k, k)
    while par[k] != k: par[k] = par[par[k]]; k = par[k]
    return k
for g in HI["families"] + TH.get("similar", []):
    for k in g[1:]: par[F(k)] = F(g[0])
for e in seq:
    for s in SLOTS: F(f"{e}:{s}-1")
G = collections.defaultdict(list)
for k in list(par): G[F(k)].append(k)
FAMS = []
for g in G.values():
    g = sorted(g, key=lambda k: pos[ex(k)])
    FAMS.append({"keys": g, "idx": [pos[ex(k)] for k in g], "slot": collections.Counter(slot(k) for k in g).most_common(1)[0][0]})
FAM_OF = {k: f for f in FAMS for k in f["keys"]}
H_START = pos["r01-2"]  # これより前は、さらに古い回（H24〜H26）が手元に無く「初出」に見える問題が多いので数えない

def bucket(L, n): return (L if L <= 5 else min(L, 13) // 2 * 2, min(n, 3))
def hazard(T, prior=8.0, lo=0):
    opp = collections.Counter(); hit = collections.Counter()
    for f in FAMS:
        for t in range(max(H_START, lo), T):
            prev = [i for i in f["idx"] if lo <= i < t]
            if not prev: continue
            b = bucket(t - max(prev), len(prev)); opp[b] += 1; hit[b] += t in f["idx"]
    def h(L, n):
        b = bucket(L, n); pr = 0.15 if 5 <= L <= 12 else 0.01
        return (hit[b] + pr * prior) / (opp[b] + prior)
    return h, opp, hit

def rep_key(f, T):
    """表示・出題に使う問題：T より前で解ける（収録10回か extra）最新のもの、無ければ最新のもの"""
    ks = [k for k in f["keys"] if pos[ex(k)] < T]
    sv = [k for k in ks if SOLVABLE(k)]
    return (sv or ks)[-1]

def theme_of(f, T):
    for k in reversed([k for k in f["keys"] if pos[ex(k)] < T]):
        if P.get(k): return P[k]
    return None

def predict(T, lo=0):
    """回 T を予想。lo：これより前の回は見ない（直近10回だけで予想した場合の比較用）"""
    h = hazard(T, lo=lo)[0]
    cand = collections.defaultdict(list)
    for f in FAMS:
        prev = [i for i in f["idx"] if lo <= i < T]
        if not prev: continue
        L = T - max(prev); n = len(prev)
        cand[f["slot"]].append({"f": f, "p": h(L, n), "lag": L, "n": n, "key": rep_key(f, T), "theme": theme_of(f, T)})
    out = {}
    for s in SLOTS:
        cs = sorted(cand[s], key=lambda c: -c["p"])
        tot = sum(c["p"] for c in cs); prep = min(0.95, tot)
        if tot > prep:
            for c in cs: c["p"] *= prep / tot
        # 新作の場合のテーマ：直近10回でその位置に出たテーマの頻度 × 空き具合
        cnt = collections.Counter(); last = {}
        win = list(range(max(D0, T - 10), T))
        for t in win:
            th = P.get(f"{seq[t]}:{s}-1")
            if th: cnt[th] += 1; last[th] = t
        tw = {th: n * min(1.5, 0.4 + (T - last[th]) / (len(win) / n)) for th, n in cnt.items()}
        twt = sum(tw.values()) or 1
        thp = collections.Counter()
        for th, w in tw.items(): thp[th] += (1 - prep) * w / twt
        known = sum(c["p"] for c in cs if c["theme"])
        for c in cs:
            if c["theme"]: thp[c["theme"]] += c["p"] * (prep / known if known else 0)
        out[s] = {"prep": prep, "cand": cs, "themes": sorted(thp.items(), key=lambda x: -x[1])}
    return out

def evaluate(rounds, lo_fn=lambda T: 0):
    r = collections.Counter(); exp = 0.0
    for T in rounds:
        fc = predict(T, lo=lo_fn(T))
        for s in SLOTS:
            act = FAM_OF[f"{seq[T]}:{s}-1"]
            r["slots"] += 1
            r["rep"] += any(lo_fn(T) <= i < T for i in act["idx"])
            ids = [c["f"] is act for c in fc[s]["cand"]]
            for K in (1, 2, 3, 5): r[f"top{K}"] += any(ids[:K])
            th = [t for t, _ in fc[s]["themes"]]; a = P.get(f"{seq[T]}:{s}-1")
            r["t1"] += th[:1] == [a]; r["t3"] += a in th[:3]
            exp += fc[s]["prep"]
    r["exp"] = round(exp, 1)
    return r

def report(label, r):
    pc = lambda a: f"{100 * a / r['slots']:.0f}%"
    print(f"{label:22s} {r['slots']}問（再出題 {r['rep']}・予想 {r['exp']}）: 本命1問 {r['top1']}({pc(r['top1'])}) "
          f"上位3問 {r['top3']}({pc(r['top3'])}) 上位5問 {r['top5']}({pc(r['top5'])}) | テーマ本命 {pc(r['t1'])} 3番手まで {pc(r['t3'])}")

BETA = 0.1      # 小問スコアでのテーマ出題確率の重み
EXTRA_P = 0.06  # 収録外の問題を extra.json に入れる目安（各位置の上位5候補かつこの確率以上）
B0 = pos["r06-1"]

if __name__ == "__main__":
    win10 = lambda T: max(0, T - 10)
    if "--compare" in sys.argv:
        for rounds in (range(B0, N), range(D0, N)):
            report(f"22回で予想 {seq[rounds.start]}〜", evaluate(rounds))
            report(f"直近10回だけ {seq[rounds.start]}〜", evaluate(rounds, win10))

    fc = predict(N); h, opp, hit = hazard(N)
    bt = evaluate(range(B0, N)); btw = evaluate(range(B0, N), win10)
    # 小問ごとのスコア（解ける問題 = 収録10回 + extra）
    pf = {}; pt = collections.Counter()
    for s, v in fc.items():
        for c in v["cand"]:
            for k in c["f"]["keys"]: pf[k] = c
        for th, p in v["themes"]: pt[th] = 1 - (1 - pt[th]) * (1 - p)
    items = sorted(k for k in par if SOLVABLE(k))
    sc = {k: (pf[k]["p"] if k in pf else 0) + BETA * pt.get(P.get(k), 0) for k in items}
    order = sorted(items, key=lambda k: -sc[k])
    parts = {}
    for i, k in enumerate(order):
        frac = i / len(order); star = 3 if frac < 0.25 else 2 if frac < 0.60 else 1
        c = pf.get(k); why = []
        if c:
            if c["p"] >= 0.08: why.append(f"そのまま出る見込み {round(c['p'] * 100)}%")
            if c["lag"] <= 4: why.append(f"{c['lag']}回前に出たばかり（直近は出にくい）")
            elif c["lag"] <= 12: why.append(f"前回の出題から{c['lag']}回（再出題が多い間隔）")
            else: why.append(f"{c['lag']}回出ていない（出る見込み小）")
            if c["n"] >= 2: why.append(f"これまで{c['n']}回出題")
        if P.get(k): why.append(f"テーマ出題 {round(pt[P[k]] * 100)}%")
        parts[k] = {"s": round(sc[k], 3), "star": star, "why": why}
    slots, wanted = [], []
    for s in SLOTS:
        v = fc[s]
        for c in v["cand"][:5]:
            if c["p"] >= EXTRA_P and not any(ex(k) in drill for k in c["f"]["keys"]):
                wanted.append((s, c["f"]["keys"][-1], round(c["p"], 2), c["f"]["keys"][-1] in EXTRA_KEYS))
        slots.append({"slot": s, "prep": round(v["prep"], 2),
                      "themes": [{"id": t, "p": round(p, 3)} for t, p in v["themes"][:4] if t],
                      "qs": [{"key": c["key"], "fam": c["f"]["keys"], "p": round(c["p"], 3), "lag": c["lag"], "n": c["n"]}
                             for c in v["cand"][:5] if c["p"] >= 0.03 and SOLVABLE(c["key"])]})
    exp_rep = sum(v["prep"] for v in fc.values())
    byex = {seq[T]: sum(1 for s in SLOTS if any(i < T for i in FAM_OF[f"{seq[T]}:{s}-1"]["idx"])) for T in range(N)}
    hz = collections.Counter(); hn = collections.Counter()
    for (L, n), v in opp.items(): hn[L] += v; hz[L] += hit[(L, n)]
    out = {"schema": 2, "nextRound": int(next_round), "parts": parts, "slots": slots, "expectedRepeats": round(exp_rep, 1),
           "hazard": {str(L): {"hit": hz[L], "n": hn[L]} for L in sorted(hn)},
           "repeatsByExam": byex, "history": {"from": seq[0], "exams": N, "labels": {e["id"]: e["label"] for e in HI["exams"]}},
           "backtest": {"from": seq[B0], "to": seq[-1], "rounds": N - B0, **{k: bt[k] for k in ("slots", "rep", "top1", "top3", "top5", "t1", "t3", "exp")},
                        "window10": {k: btw[k] for k in ("rep", "top1", "top3", "top5", "t1")}}}
    (ROOT / "data/forecast.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"wrote data/forecast.json（{len(parts)}問・次回 第{next_round}回・再出題の見込み {exp_rep:.1f}問）")
    report("検証（22回で予想）", bt); report("検証（直近10回だけ）", btw)
    if wanted:
        print("収録外で予想の高い問題（位置, 問題, 確率, extra.json に収録済みか）:")
        for w in wanted: print("  ", w)
