"""電気通信システムドリル：次回の出題予想を計算し data/forecast.json に書き出す。

使い方: python3 system/tools/forecast.py [--compare]
  問題データ（data/*.json）・themes.json（テーマと再出題グループ）を変えたら実行し直す。
  --compare を付けると、予想方法の候補を過去の回で検証した比較表も表示する。

■ 過去10回（R3-2〜R8-1）の分析で分かったこと
  1. 再出題が急増：R6-1 以降は毎回5〜12問（20問中）が過去問とほぼ同じ文面。R7-1〜R8-1 は 10〜12問。
  2. 再出題は「4〜9回前」の回から：まだ一度も再出題されていない問題が次の回に出る割合は、
     5回前 22%・6回前 16%・7回前 23%・8回前 15%・9回前 14%・4回前 6%、3回前までは ほぼ0%。
  3. 再出題は 49問中46問が同じ問題番号（位置）。問題番号ごとに分野も固定（問1・2 電磁気、問11 トラヒック…）。
  4. 一度再出題された問題がもう一度出たのは 48グループ中1つだけ（使い回しは1回きりの傾向）。
■ 予想の方法（hazard モデル）
  ・過去問1問ごとに「次回そのまま出る確率」= 経過回数ごとの出現率 h(経過) × 新鮮さ
    （既に再出題済みなら ×0.1。別の位置に移って出る分は全体の約5%として小さく配分）。
    h は「予想する回より前の回だけ」から数え直す（検証でも未来の情報を使わない）。少ない件数は事前分布で平滑化。
  ・位置ごとに、候補の確率の合計×0.9（R6-1〜R8-1 の実際の再出題数に合うよう補正）を「再出題される確率」とし、残りは新作問題として、その位置で出たテーマの頻度
    （空きが長いほど少し上げる）でテーマを割り振る。
  ・小問の予想スコア s = 同じ問題が出る確率 + 0.1 ×（その問題のテーマがどこかの位置に出る確率）。
    予想度3/2/1 = スコア順位の上位25% / 次の35% / 残り。
■ 検証：R6-1〜R8-1 の各回を、それより前の回だけで予想して答え合わせ（--compare で旧方式と比較）。
"""
import json, re, collections, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
man = load("data/exams.json"); TH = load("data/themes.json")
seq = [e["id"] for e in reversed(man["exams"]) if e.get("file")]  # 古い回 → 新しい回
N = len(seq); pos = {e: i for i, e in enumerate(seq)}
m = re.search(r"第(\d)回", man.get("nextExam", {}).get("label", "")); next_round = m.group(1) if m else "2"
P = TH["parts"]                                  # "回:問-1" -> theme
tname = {t["id"]: t["name"] for t in TH["themes"]}
fam = {k: [k] for k in P}
for g in TH.get("similar", []):
    for k in g: fam[k] = g
ex = lambda k: k.split(":")[0]
slot = lambda k: int(k.split(":")[1].split("-")[0])
SLOTS = sorted({slot(k) for k in P})
TOPIC = {}  # "回:問-1" -> 分野
for e in seq:
    for q in load(f"data/{e}.json")["questions"]:
        for p_ in q["parts"]: TOPIC[f"{e}:{q['no']}-{p_['no']}"] = p_["items"][0]["topic"]
B0 = 5  # 検証の最初の回（index）：R6-1

def short(e): return re.sub(r"令和(\d+)年度 第(\d)回", r"R\1-\2", next(x["label"] for x in man["exams"] if x["id"] == e))

# ---------- hazard：経過回数ごとの「未使用の問題がその回に出る」割合（T より前の回だけで数える） ----------
def hazard(T, prior_n=12.0):
    opp = collections.Counter(); hit = collections.Counter()
    for t in range(1, T):
        for k in P:
            i = pos[ex(k)]; L = t - i
            if L < 1: continue
            f = fam[k]
            if any(i < pos[ex(o)] < t for o in f): continue      # 既に後で使われた → 対象外
            if any(pos[ex(o)] < i for o in f): continue          # それ自体が再出題 → 別扱い
            opp[L] += 1; hit[L] += any(pos[ex(o)] == t for o in f)
    # 事前分布：4回前以上は 0.15、3回前以下は 0.01（R3〜R5 の頃は再出題がほぼ無く、件数が少ないため）
    h = {}
    for L in range(1, N + 2):
        pr = 0.15 if L >= 4 else 0.01
        h[L] = (hit[L] + pr * prior_n) / (opp[L] + prior_n)
    return h, opp, hit

def state(k, T):
    """回 T（T 回目を予想）時点での問題 k の状態。latest=k の家族で T より前の最新の出題、used=再出題済みか"""
    f = [o for o in fam[k] if pos[ex(o)] < T]
    latest = max(f, key=lambda o: pos[ex(o)])
    return latest, len(f) > 1

def predict(T, cfg):
    """回 T を予想。cfg: lagw(dict or None=hazard), used, other, newc, gapb"""
    h = cfg["lagw"] if cfg.get("lagw") else hazard(T)[0]
    keys = [k for k in P if pos[ex(k)] < T]
    fams = {}
    for k in keys:
        latest, used = state(k, T)
        fams[tuple(sorted(o for o in fam[k] if pos[ex(o)] < T))] = (latest, used)
    slot_topics = {s: {TOPIC[f"{seq[t]}:{s}-1"] for t in range(T)} for s in SLOTS}
    out = {}
    for s in SLOTS:
        cand = []
        for fk, (latest, used) in fams.items():
            L = T - pos[ex(latest)]
            w = h.get(L, h[max(h)]) * (cfg["used"] if used else 1.0)
            if not any(slot(o) == s for o in fk):
                # 別の位置に移って出る分：その位置で過去に出た分野なら near、そうでなければ other（ごく少ない）
                near = TOPIC[latest] in slot_topics[s]
                w *= (cfg["near"] if near else cfg["other"]) / len(SLOTS)
            if w > 0: cand.append({"fam": fk, "key": latest, "lag": L, "w": w, "theme": P[latest], "used": used})
        tot = sum(c["w"] for c in cand)
        prep = min(0.95, cfg["k"] * tot)             # この位置が再出題になる確率（k：過去の回の再出題数に合うよう補正）
        for c in cand: c["p"] = c["w"] / tot * prep if tot else 0
        cand.sort(key=lambda c: -c["p"])
        # 新作の場合のテーマ：その位置で過去に出たテーマの頻度 × 空き具合
        cnt = collections.Counter(); last = {}
        for t in range(T):
            th = P.get(f"{seq[t]}:{s}-1")
            if th: cnt[th] += 1; last[th] = t
        tw = {}
        for th, n in cnt.items():
            gap = T - last[th]; per = T / n
            tw[th] = n * (min(1.5, 0.4 + gap / per) if cfg["gapb"] else 1.0)
        twt = sum(tw.values()) or 1
        thp = collections.Counter()
        # テーマの予想は補正前の確率で混ぜる（検証で、再出題候補のテーマを重く見るほうが当たった）
        pt_rep = min(0.95, tot)
        for th, w in tw.items(): thp[th] += (1 - pt_rep) * w / twt
        for c in cand: thp[c["theme"]] += c["w"] / tot * pt_rep if tot else 0
        out[s] = {"prep": prep, "cand": cand, "themes": sorted(thp.items(), key=lambda x: -x[1])}
    return out

def legacy(T):
    """旧方式（法規ドリルと同じ考え方）：位置のテーマ確率 × 固定の間隔重み × 同じ位置 1.2"""
    LAGW = {1: 0.1, 2: 0.4, 3: 1, 4: 0.9, 5: 0.9, 6: 0.9, 7: 0.6}
    out = {}
    for s in SLOTS:
        cnt = collections.Counter(); last = {}
        for t in range(T):
            th = P[f"{seq[t]}:{s}-1"]; cnt[th] += 1; last[th] = t
        sc = {}
        for th, n in cnt.items():
            fr = n / T; gap = T - last[th]; per = T / n
            sc[th] = fr if fr >= 0.7 else fr * min(1.5, 0.4 + gap / per)
        tot = sum(sc.values()); thp = {th: v / tot for th, v in sc.items()}
        cand = {}
        for k in P:
            if pos[ex(k)] >= T or P[k] not in thp: continue
            if any(pos[ex(k)] < pos[ex(o)] < T for o in fam[k]): continue  # 最新版だけ
            lag = T - pos[ex(k)]
            w = thp[P[k]] * LAGW.get(lag, 0.4) * (1.2 if slot(k) == s else 1)
            f = tuple(sorted(o for o in fam[k] if pos[ex(o)] < T))
            if f not in cand or cand[f]["w"] < w: cand[f] = {"fam": f, "key": k, "lag": lag, "w": w, "theme": P[k]}
        out[s] = {"cand": sorted(cand.values(), key=lambda c: -c["w"]), "themes": sorted(thp.items(), key=lambda x: -x[1])}
    return out

def actual_repeat(T, s):
    k = f"{seq[T]}:{s}-1"; prev = [o for o in fam[k] if pos[ex(o)] < T]
    return set(prev)

def item_scores(fc, T):
    """小問ごとの予想スコア：同じ問題が出る確率 + 0.5 × テーマがどこかに出る確率"""
    pf = collections.Counter(); pt = collections.Counter()
    for s, v in fc.items():
        for c in v["cand"]:
            for o in c["fam"]: pf[o] += c.get("p", c["w"])
        for th, p in v["themes"]: pt[th] = 1 - (1 - pt[th]) * (1 - p) if pt[th] else p
    return {k: pf[k] + BETA * pt[P[k]] for k in P if pos[ex(k)] < T}, pf, pt

def evaluate(fn, label, rounds=range(B0, N)):
    r = collections.Counter()
    for T in rounds:
        fc = fn(T)
        sc, _, _ = item_scores(fc, T)
        order = sorted(sc, key=lambda k: -sc[k]); star3 = set(order[: round(len(order) * 0.25)])
        for s in SLOTS:
            act = P[f"{seq[T]}:{s}-1"]; th = [t for t, _ in fc[s]["themes"]]
            r["slots"] += 1; r["t1"] += th[:1] == [act]; r["t2"] += act in th[:2]; r["t3"] += act in th[:3]
            rep = actual_repeat(T, s)
            if rep:
                cs = fc[s]["cand"]
                r["rep"] += 1
                r["top1"] += bool(cs) and bool(set(cs[0]["fam"]) & rep)
                r["top3"] += any(set(c["fam"]) & rep for c in cs[:3])
                r["star3"] += bool(rep & star3)
            # 予想の高い順に並べたとき実際の問題（再出題元・同テーマ）が何番目か
        r["star3n"] += len(star3)
    return label, r

def report(label, r):
    pc = lambda a, b: f"{100 * a / b:.0f}%" if b else "-"
    print(f"{label:26s} テーマ本命 {pc(r['t1'], r['slots'])}  2番手まで {pc(r['t2'], r['slots'])}  3番手まで {pc(r['t3'], r['slots'])}"
          f" | 再出題 {r['rep']}問: 本命1問 {r['top1']}({pc(r['top1'], r['rep'])}) 上位3問 {r['top3']}({pc(r['top3'], r['rep'])})"
          f" 予想度3 {r['star3']}({pc(r['star3'], r['rep'])})")

BETA = 0.1  # 小問スコアでのテーマ出題確率の重み
BASE = {"lagw": None, "used": 0.1, "other": 0.1, "near": 0.1, "gapb": True, "k": 0.9}

if __name__ == "__main__":
    if "--compare" in sys.argv:
        h, opp, hit = hazard(N)
        print("経過回数ごとの出現率（全期間）:", {L: f"{hit[L]}/{opp[L]}" for L in sorted(opp)})
        report(*evaluate(legacy, "旧方式（法規と同じ）"))
        report(*evaluate(lambda T: predict(T, BASE), "hazard（採用）"))
        report(*evaluate(lambda T: predict(T, {**BASE, "used": 1.0}), "hazard・再使用も同等"))
        report(*evaluate(lambda T: predict(T, {**BASE, "gapb": False}), "hazard・空き補正なし"))
        report(*evaluate(lambda T: predict(T, {**BASE, "k": 1.0}), "hazard・補正なし"))
        report(*evaluate(lambda T: predict(T, {**BASE, "other": 1.0, "near": 1.0}), "hazard・別位置を位置と同等"))
        flat = {L: (0.18 if 4 <= L <= 9 else 0.15 if L > 9 else 0.0) for L in range(1, N + 2)}
        report(*evaluate(lambda T: predict(T, {**BASE, "lagw": flat}), "固定の重み(4〜9回前)"))

    # ---------- 次回（T=N）の予想を書き出す ----------
    fc = predict(N, BASE); h, opp, hit = hazard(N)
    sc, pf, pt = item_scores(fc, N)
    label, bt = evaluate(lambda T: predict(T, BASE), "hazard")
    _, btl = evaluate(legacy, "legacy")
    # 根拠ラベル
    rep_slot = {}
    for s, v in fc.items():
        for c in v["cand"]:
            for o in c["fam"]: rep_slot[o] = max(rep_slot.get(o, 0), c["p"])
    out = {}
    order = sorted(P, key=lambda k: -sc[k])
    for i, k in enumerate(order):
        frac = i / len(order)
        star = 3 if frac < 0.25 else 2 if frac < 0.60 else 1
        latest, used = state(k, N); L = N - pos[ex(latest)]
        why = []
        if pf[k] >= 0.12: why.append(f"そのまま再出題 {round(pf[k] * 100)}%")
        if 4 <= L <= 9 and not used: why.append(f"{L}回前（再出題が多い間隔）")
        if used: why.append("再出題済み（再々出題はまれ）")
        if L <= 3 and not used: why.append(f"{L}回前（直近は再出題されにくい）")
        why.append(f"テーマ出題 {round(pt[P[k]] * 100)}%")
        out[k] = {"s": round(sc[k], 3), "star": star, "why": why}
    # 位置ごと
    slots = []
    for s in SLOTS:
        v = fc[s]
        slots.append({"slot": s, "prep": round(v["prep"], 2),
                      "themes": [{"id": t, "p": round(p, 3)} for t, p in v["themes"][:4]],
                      "qs": [{"key": c["key"], "fam": list(c["fam"]), "p": round(c["p"], 3), "lag": c["lag"]} for c in v["cand"][:3] if c["p"] >= 0.02]})
    exp_rep = sum(v["prep"] for v in fc.values())
    recent = {seq[T]: sum(1 for s in SLOTS if actual_repeat(T, s)) for T in range(N)}
    out_all = {"schema": 1, "nextRound": int(next_round), "parts": out, "slots": slots,
               "expectedRepeats": round(exp_rep, 1),
               "hazard": {str(L): {"hit": hit[L], "n": opp[L]} for L in sorted(opp)},
               "repeatsByExam": recent,
               "backtest": {"from": seq[B0], "to": seq[-1], "rounds": N - B0, **{k: bt[k] for k in ("slots", "t1", "t2", "t3", "rep", "top1", "top3", "star3")},
                            "legacy": {k: btl[k] for k in ("t1", "t2", "rep", "top1", "top3", "star3")}}}
    (ROOT / "data/forecast.json").write_text(json.dumps(out_all, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"wrote data/forecast.json（{len(out)}問・次回 第{next_round}回・再出題の見込み {exp_rep:.1f}問）")
    report("検証（採用方式）", bt)
