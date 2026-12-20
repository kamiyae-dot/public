"""出題予想（小問ごと）を計算して data/forecast.json に書き出す。

使い方: python3 denso/tools/forecast.py   （リポジトリのどこから実行してもよい）
問題データ（data/*.json）や themes.json を変えたら実行し直す。

スコア = テーマの前回出題からの間隔ごとの次回出題率 + 2 × 同じ問題の再出題見込み
  （線路設備で使う出題割合・回区分・定番位置は、伝送交換では R6-1〜R8-1 の答え合わせで当たらなかったので使わない）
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
# 区切りは粗く：前回からの間隔 1〜3回／4〜8回／9回以上 × テーマが出ていない回数 1回／2〜3回／4回以上。
# 線路設備と同じ「これまでの出題 1回／2回以上」で分けるより、同じ数を選んだときの的中が多い
# （R6-1〜R8-1 で毎回上位50問：28 対 17、R4-1〜R8-1：33 対 20）。
# 伝送交換は「回数」の代わりに「そのテーマが何回出ていないか（1回／2〜3回／4回以上）」で分ける。
# 同じ問題でも、テーマが直前の回に別の形で出ていると再出題されにくい（R4-1〜R8-1 の前回から4〜8回の問題で、
# テーマが前回出た 2.2%・4回以上出ていない 10.2%）。古い回の小問のテーマは history.json の unitTheme（自動で付けたもの）。
UT = HI.get("unitTheme", {})
thk = lambda k: TH["parts"].get(k) or UT.get(k)
TIDX_ALL = collections.defaultdict(set)
for k in units:
    if thk(k): TIDX_ALL[thk(k)].add(P[exk(k)])
FTH = {r: thk(ks[-1]) for r, ks in FAM.items()}
def theme_gap(r, t):
    return t - max(i for i in TIDX_ALL.get(FTH[r], set()) | set(FIDX[r]) if i < t)
bucket = lambda r, t, prev: (0 if t - prev[-1] <= 3 else 1 if t - prev[-1] <= 8 else 2,
                             0 if theme_gap(r, t) <= 1 else 1 if theme_gap(r, t) <= 3 else 2)

def hazard(T):
    """T より前の回だけで、(前回からの回数, それまでの出題回数) ごとの再出題率を数える"""
    opp = collections.Counter(); hit = collections.Counter()
    for r, idx in FIDX.items():
        for t in range(H_START, T):
            prev = [i for i in idx if i < t]
            if not prev: continue
            b = bucket(r, t, prev); opp[b] += 1; hit[b] += t in idx
    base = sum(hit.values()) / max(1, sum(opp.values()))   # 全体の再出題率に寄せて平滑化
    def h(r, t, prev, prior=20.0):
        b = bucket(r, t, prev); return (hit[b] + base * prior) / (opp[b] + prior)
    return h, opp, hit

def fam_probs(T):
    h, _, _ = hazard(T)
    out = {}
    for r, idx in FIDX.items():
        prev = [i for i in idx if i < T]
        if prev: out[r] = (h(r, T, prev), T - prev[-1], len(prev), theme_gap(r, T))
    return out

# 検証：R6-1〜R8-1 の各回を、それより前の回だけで予想して答え合わせ。
# 画面の「再出題パック」と同じ選び方（ドリルに収録された回にある問題のうち、見込みが最も高い区分＝top_p の9割以上）で、
# 選ばれた数と、実際の再出題のうちいくつ入ったかを数える（順位で切らないので同点の並びに左右されない）
def top_p(fp): return 0.9 * max(v[0] for v in fp.values())
bt = {"rounds": 0, "rep": 0, "repDrill": 0, "picked": 0, "hit": 0, "cands": 0, "from": None, "to": None}
for e in [x for x in seq if P[x] >= P.get("r06-1", NA)]:
    T = P[e]; fp = fam_probs(T)
    indrill = {r for r in fp if any(exk(x) in seq and P[exk(x)] < T for x in FAM[r])}
    th = top_p({r: fp[r] for r in indrill})
    picked = {r for r in indrill if fp[r][0] >= th}
    actual = {r for r in fp if T in FIDX[r]}
    bt["rounds"] += 1; bt["rep"] += len(actual); bt["repDrill"] += len(actual & indrill)
    bt["picked"] += len(picked); bt["hit"] += len(actual & picked); bt["cands"] += len(indrill)
    bt["from"] = bt["from"] or e; bt["to"] = e
h_next, opp, hit = hazard(NA)
FP = fam_probs(NA)
expected = sum(p for p, *_ in FP.values())
REP_MIN = top_p({r: v for r, v in FP.items() if any(exk(x) in seq for x in FAM[r])})
label_of = {e["id"]: e["label"] for e in HI["exams"] + man["exams"]}
short = lambda e: re.sub(r"令和(\d+)年度 第(\d)回", r"R\1-\2", re.sub(r"平成(\d+)年度 第(\d)回", r"H\1-\2", label_of.get(e, e))).replace("令和元年度 第2回", "R1-2")

def rep_prob(k):
    """小問 k が属する同じ問題グループの次回出題確率と根拠。最新の収録版でない古い版は半分に割り引く"""
    r = FOF.get(k)
    if r not in FP: return 0.0, None
    p, lag, n, tg = FP[r]
    solv = [x for x in FAM[r] if exk(x) in seq or x in EXTRA_KEYS]
    p_k = p if (solv and solv[-1] == k) else p * 0.5
    last = exk(FAM[r][-1])
    return p_k, (lag, n, last, tg)

EXTRA_KEYS = {u["key"] for e in EXTRA["exams"] for u in e["parts"]} if EXTRA["exams"] else set()

# 伝送交換はテーマの出題回数では次回を当てられない（R6-1〜R8-1 で、よく出るテーマもそうでないテーマも次回の出題は約3割）。
# 当たるのは「前回の出題から何回空いたか」で、直前に出たテーマは出にくく、間が空くほど出やすい。
# そこで、収録10回だけで テーマの間隔（1/2/3/4回以上）ごとの次回出題率を数え、それをテーマの点にする。
def theme_gap_rate(idx_by_theme, T):
    opp = collections.Counter(); hit = collections.Counter()
    for idx in idx_by_theme.values():
        for u in range(1, T):
            prev = [i for i in idx if i < u]
            if prev: b = min(u - prev[-1], 4); opp[b] += 1; hit[b] += u in idx
    base = sum(hit.values()) / max(1, sum(opp.values()))
    return {b: (hit[b] + base * 10) / (opp[b] + 10) for b in range(1, 5)}
TIDX = {t: sorted({seq.index(parts[k]["ex"]) for k in ks}) for t, ks in by_th.items()}
GAP_RATE = theme_gap_rate(TIDX, N)

out = {}
for k, v in parts.items():
    t = info[v["th"]]; why = []
    gap = N - TIDX[v["th"]][-1]; s = GAP_RATE[min(gap, 4)]
    if gap == 1: why.append("前回出たテーマ・次回は少なめ")
    elif gap >= 3: why.append(f"{gap}回出ていないテーマ")
    pk, info_r = rep_prob(k)
    s += 2.0 * pk
    if info_r and info_r[1] >= 2 and pk >= REP_MIN:
        lag, n, last, tg = info_r
        why.insert(0, f"{lag}回前（{short(last)}）に出題・過去{n}回" + ("・再出題が多い間隔" if 4 <= lag <= 8 else ""))
    elif info_r and pk >= REP_MIN:
        lag, tg = info_r[0], info_r[3]
        why.insert(0, f"{lag}回前に出題" + ("・再出題が多い間隔" if 4 <= lag <= 8 else ""))
    if not why: why.append(f"出題 {t['count']}/{N}回")
    out[k] = dict(s=round(s, 3), why=why, n=v["n"])
    if info_r and pk >= REP_MIN: out[k]["rp"] = round(pk, 3)  # 再出題の見込み（直前パック用）

total = sum(v["n"] for v in out.values()); acc = 0
for k in sorted(out, key=lambda k: -out[k]["s"]):
    frac = acc / total; acc += out[k]["n"]
    out[k]["star"] = 3 if frac < 0.25 else 2 if frac < 0.60 else 1
for v in out.values(): del v["n"]
(ROOT / "data/forecast.json").write_text(json.dumps(
    {"schema": 1, "nextRound": int(next_round), "parts": {k: out[k] for k in out},
     "repeat": {"expected": round(expected, 1), "backtest": bt, "exams": NA,
                "from": short(ALL[0]), "lastRepeats": {short(e): sum(1 for r in FIDX if P[e] in FIDX[r] and FIDX[r][0] < P[e]) for e in seq[-5:]}}},
    ensure_ascii=False, indent=0), encoding="utf-8")
print(f"wrote data/forecast.json ({len(out)} parts, next round 第{next_round}回)")
print("theme gap rate:", {b: round(r, 3) for b, r in GAP_RATE.items()})
print(f"repeat: expected {expected:.1f} next; backtest {bt}")
# 収録外の候補：次回確率が高く、解ける版が収録10回に無いグループ
cand = sorted([(FP[r][0], r) for r in FP if not any(exk(x) in seq for x in FAM[r])], reverse=True)
print("extra candidates (p, members):")
for p, r in cand[:25]: print(f"  {p:.3f}", FAM[r], "(収録済)" if any(x in EXTRA_KEYS for x in FAM[r]) else "")
