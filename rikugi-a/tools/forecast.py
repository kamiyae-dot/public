"""無線工学Aドリル：次回の出題予想を計算し data/forecast.json に書き出す。

使い方: python3 rikugi-a/tools/forecast.py   （先に tools/history.py と tools/build.py を実行しておく）

■ 分かったこと（2012年7月期〜2026年7月期の36回分）
  ・25問のうち7割以上が過去問の再出題（数値や問い方だけ変えた類題を含む）。
  ・直前の期からはほぼ出ない。再出題は2〜7期後（1〜3年半後）に集中し、3〜4期後が最多。8期を超えると減り、11期以上はまれ。
  ・問題の並びは分野順だが、番号は3つほど前後する。だから「問◯の予想」ではなく、分野ごとに予想する。
■ 方法
  同じ問題のグループごとに「次の1回（25問）に出る確率」= h(最後に出てから何期か)。
  これまで1回だけの問題は低め、2回以上の問題は高めに補正する（1回だけ 約9%・2回以上 約14%／2〜7期後のとき）。
  h は予想する回より前の回だけから数える（検証でも未来の情報を使わない）。件数が少ない所は全体の平均へ寄せる。
■ 検証：2024年1月期〜2026年7月期の6回を、それぞれ前の回だけで予想して答え合わせ。
"""
import json, collections, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
load = lambda p: json.loads((R / p).read_text(encoding="utf-8"))
MAN, TH, HI = load("data/exams.json"), load("data/themes.json"), load("tools/history.json")
DRILL = [e["id"] for e in MAN["exams"]]; LAB = {e["id"]: e["label"] for e in MAN["exams"]}
EX = HI["exams"]; PERIODS = sorted({e[:7] for e in EX}); PI = {p: i for i, p in enumerate(PERIODS)}
ex = lambda k: k.split(":")[0]; per = lambda k: PI[ex(k)[:7]]; no = lambda k: int(k.split(":")[1].split("-")[0]); isB = lambda k: no(k) > 20
FAM = [sorted(g, key=lambda k: (per(k), ex(k))) for g in HI["families"]]
FAM_OF = {k: i for i, g in enumerate(FAM) for k in g}
THEME = {t["id"]: t for t in TH["themes"]}
START = 10   # これより前の期は、さらに古い回が手元に無く「初出」に見える問題が多いので数えない
CAP = 13

def hazard(T, prior=20.0):
    """期 T より前の回だけから、最後に出てから L 期後の1回に出る割合を数える"""
    opp, hit, on, hn = (collections.Counter() for _ in range(4))
    for e in EX:
        t = PI[e[:7]]
        if not START <= t < T: continue
        for g in FAM:
            pv = [per(k) for k in g if per(k) < t]
            if pv: L = min(t - max(pv), CAP); y = any(ex(k) == e for k in g); opp[L] += 1; hit[L] += y; on[L, len(pv) > 1] += 1; hn[L, len(pv) > 1] += y
    base = sum(hit.values()) / max(1, sum(opp.values()))
    # 隣の間隔とならして、たまたまの凸凹を減らす（1期後と CAP はそのまま）
    def h1(L):
        L = min(L, CAP); ls = [L] if L in (1, CAP) else [x for x in (L - 1, L, L + 1) if 1 < x < CAP]
        w = {x: 1 if x == L else .5 for x in ls}
        return (sum(hit[x] * w[x] for x in ls) + base * prior) / (sum(opp[x] * w[x] for x in ls) + prior)
    # 1回しか出ていない問題と、2回以上出た問題の出やすさの違い（同じ間隔どうしで比べた倍率）
    fac = {m: (sum(v for (L, b), v in hn.items() if b == m) + prior) / (sum(h1(L) * v for (L, b), v in on.items() if b == m) + prior) for m in (False, True)}
    return lambda L, n=2: h1(L) * fac[n > 1], opp, hit

def predict(T, drill_only=True):
    h = hazard(T)[0]; out = []
    for i, g in enumerate(FAM):
        pv = [k for k in g if per(k) < T]
        if not pv: continue
        sv = [k for k in pv if ex(k) in DRILL and k in TH["parts"]]
        if drill_only and not sv: continue
        L = T - per(pv[-1]); out.append({"fam": i, "key": (sv or pv)[-1], "lag": L, "n": len(pv), "p": h(L, len(pv))})
    # 同じ確率なら、これまでの出題回数が多い問題 → 新しい問題の順
    return sorted(out, key=lambda c: (-c["p"], -c["n"], ex(c["key"])), reverse=False)

def pick(c, k): return [x for x in c if not isB(x["key"])][:k * 20] + [x for x in c if isB(x["key"])][:k * 5]

def main():
    N = len(PERIODS); rounds = [e for e in EX if e[:7] >= "2024-01"]
    bt = collections.Counter()
    for e in rounds:
        c = predict(PI[e[:7]], drill_only=False); act = {FAM_OF[k] for k in FAM_OF if ex(k) == e}
        bt["slots"] += 25; bt["rep"] += sum(any(per(k) < PI[e[:7]] for k in FAM[f]) for f in act)
        for k in (1, 2, 3): bt[f"top{k}"] += len(act & {x["fam"] for x in pick(c, k)}); bt[f"pool{k}"] += len(pick(c, k))
        bt["cand"] += len(c); bt["cover5y"] += sum(any(PI[e[:7]] - 10 <= per(k) < PI[e[:7]] for k in FAM[f]) for f in act)
    c = predict(N); h, opp, hit = hazard(N)
    exp = min(25, sum(x["p"] for x in predict(N, False)))
    byfam = {x["fam"]: x for x in c}
    keys = [k for k in TH["parts"] if ex(k) in DRILL]
    themeP = {}
    for x in c:
        t = TH["parts"][x["key"]]; themeP[t] = 1 - (1 - themeP.get(t, 0)) * (1 - x["p"])
    sc = {k: byfam[FAM_OF[k]]["p"] + .05 * themeP.get(TH["parts"][k], 0) + .001 * min(byfam[FAM_OF[k]]["n"], 9) for k in keys}
    order = sorted(keys, key=lambda k: -sc[k]); parts = {}
    for i, k in enumerate(order):
        x = byfam[FAM_OF[k]]; L = x["lag"]; fr = i / len(order)
        why = [f"再出題の見込み {round(x['p'] * 100)}%"]
        why.append("前の期に出たばかり（出にくい）" if L == 1 else f"前回の出題から{L}期（再出題が多い間隔）" if L <= 7 else f"{L}期出ていない")
        if x["n"] >= 2: why.append(f"2012年以降 {x['n']}回出題")
        parts[k] = {"s": round(sc[k], 4), "star": 3 if fr < .25 else 2 if fr < .6 else 1, "why": why}
    # 分野ごと：直近6回の平均出題数と、候補の多い順
    tp = lambda k: THEME[TH["parts"][k]]["topic"]; areas = []
    qmap = {(e, q["no"]): q for e in DRILL for q in load(f"data/{e}.json")["questions"]}
    qt = lambda k: qmap[ex(k), no(k)]["parts"][0]["items"][0]["topic"]
    recent = DRILL[:6]
    for t in MAN["topics"]:
        cnt = sum(1 for k in keys if ex(k) in recent and qt(k) == t["id"]) / len(recent)
        cs = [x for x in c if qt(x["key"]) == t["id"]]; n = max(3, round(cnt * 2.5)); th = {}
        for x in cs: q = TH["parts"][x["key"]]; th[q] = 1 - (1 - th.get(q, 0)) * (1 - x["p"])
        areas.append({"slot": t["id"], "avg": round(cnt, 1), "themes": [{"id": a, "p": round(p, 3)} for a, p in sorted(th.items(), key=lambda v: -v[1])[:5]],
                      "qs": [{k: (round(v, 3) if k == "p" else v) for k, v in x.items() if k != "fam"} for x in cs[:n]]})
    rep = {e: sum(any(per(k) < PI[e[:7]] for k in g) for g in FAM if any(ex(k) == e for k in g)) for e in rounds}
    out = {"schema": 3, "parts": parts, "slots": areas, "expectedRepeats": round(exp, 1),
           "sets": {"top": [x["key"] for x in pick(c, 1)], "wide": [x["key"] for x in pick(c, 2)]},
           "hazard": {str(L): {"hit": hit[L], "n": opp[L]} for L in sorted(opp)}, "repeatsByExam": rep,
           "history": {"from": EX[0], "exams": len(EX)}, "backtest": {"from": rounds[0], "to": rounds[-1], "rounds": len(rounds), **bt}}
    (R / "data/forecast.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("間隔ごと", {L: f"{hit[L]}/{opp[L]}={hit[L] / opp[L]:.1%} → {h(L):.1%}" for L in sorted(opp)})
    print("再出題", rep, "見込み", round(exp, 1)); print("検証", dict(bt)); print("候補", len(c), "分野", [(a["slot"], a["avg"], len(a["qs"])) for a in areas])
if __name__ == "__main__": main()
