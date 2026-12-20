"""法規ドリル：古い回まで含めた22回の再出題率から、次回の「本命」予想を data/forecast.json に書き出す。
あわせて、同じ問題のグループ（data/history.json の判定）を data/themes.json の similar に書き込む。

使い方: python3 tools/history.py → python3 tools/forecast.py
  ・再出題率：同じ問題のグループごとに「前回の出題から何回後か（1／2／3／4〜6／7〜8／9以上）」×
    「これまで何回出たか（1／2／3以上）」の区分で、過去にその区分から次の回に出た割合。
    （詳しい比較は docs/superpowers/specs/2026-12-20-houki-history-forecast-design.md と tools/forecast_eval.py）
  ・本命：小問の位置（問1(1)〜問5(5)）ごとに、その位置で最後に出た収録10回の問題のうち再出題率が最も高い1問。
    同じ率なら、これまでの出題回数が多い→前回の出題が新しい→位置の名前 の順。
  ・検証：収録5回目以降の各回を、それより前の回だけ（再出題率もその回より前だけで数える）で同じ選び方をして答え合わせ。
"""
import json, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
G_LABEL = ["1", "2", "3", "4-6", "7-8", "9+"]
C_LABEL = ["1", "2", "3+"]


def gb(g): return {1: 0, 2: 1, 3: 2}.get(g, 3 if g <= 6 else 4 if g <= 8 else 5)
def cb(c): return 0 if c == 1 else 1 if c == 2 else 2


def main():
    H = load("data/history.json"); man = load("data/exams.json"); th = load("data/themes.json")
    drill = [e["id"] for e in reversed(man["exams"]) if e.get("file")]
    seq = [e["id"] for e in H["exams"]] + drill
    idx = {e: i for i, e in enumerate(seq)}
    ex = lambda k: k.split(":")[0]; slot = lambda k: k.split(":")[1]
    units = [f"{e['id']}:{u}" for e in H["exams"] for u in e["units"]]
    for eid in drill:
        d = load(f"data/{eid}.json")
        units += [f"{eid}:{q['no']}-{p['no']}" for q in d["questions"] for p in q["parts"]]
    fam = {k: i for i, g in enumerate(H["families"]) for k in g}
    mem = collections.defaultdict(list)
    for k in units: mem[fam.get(k, k)].append(k)
    for f in mem: mem[f].sort(key=lambda k: idx[ex(k)])
    slots = sorted({slot(k) for k in units if ex(k) in drill}, key=lambda s: tuple(map(int, s.split("-"))))

    def rates(t):
        """区分ごとの（次の回に出た数, 対象数）。回 s < t だけで数える"""
        n = collections.Counter(); h = collections.Counter()
        for s in range(1, t):
            for m in mem.values():
                prev = [idx[ex(o)] for o in m if idx[ex(o)] < s]
                if not prev: continue
                key = (gb(s - prev[-1]), cb(len(set(prev))))
                n[key] += 1; h[key] += any(idx[ex(o)] == s for o in m)
        return n, h

    def cands(t, n, h):
        """回 t の予想候補：収録10回に出ている問題（グループの最新版）。{key: (gap, count, p)}"""
        out = {}
        for m in mem.values():
            prev = [o for o in m if idx[ex(o)] < t]
            prevd = [o for o in prev if ex(o) in drill]
            if not prevd: continue
            g, c = t - idx[ex(prev[-1])], len({ex(o) for o in prev})
            key = (gb(g), cb(c))
            out[prevd[-1]] = (g, c, (h[key] + 0.5) / (n[key] + 20))
        return out

    def top(cs):
        best = {}
        for k, (g, c, p) in cs.items():
            s = slot(k); r = (-p, -c, g, k)
            if s not in best or r < best[s][0]: best[s] = (r, k)
        return {s: best[s][1] for s in slots if s in best}

    # 検証（画面と同じ選び方）
    bt = {"rounds": 0, "reuse": 0, "top": 0, "topN": 0, "from": drill[4], "to": drill[-1]}
    for e in drill[4:]:
        t = idx[e]; n, h = rates(t)
        sel = set(top(cands(t, n, h)).values())
        bt["rounds"] += 1; bt["topN"] += len(sel)
        for k in (u for u in units if ex(u) == e):
            prev = [o for o in mem[fam.get(k, k)] if idx[ex(o)] < t and ex(o) in drill]
            if prev:
                bt["reuse"] += 1; bt["top"] += any(o in sel for o in prev)

    # 次回の予想
    t = len(seq); n, h = rates(t); cs = cands(t, n, h)
    table = [[{"hit": h[(gi, ci)], "n": n[(gi, ci)]} for ci in range(3)] for gi in range(6)]
    out = {"schema": 1, "rounds": len(seq), "first": seq[0], "last": seq[-1],
           "units": {k: [g, c, round(p, 4)] for k, (g, c, p) in sorted(cs.items())},
           "top": top(cs), "table": {"gap": G_LABEL, "count": C_LABEL, "cells": table}, "backtest": bt}
    (ROOT / "data/forecast.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # 同じ問題のグループ（収録10回に2つ以上あるもの）を themes.json の similar に
    sim = [[k for k in m if ex(k) in drill] for m in mem.values()]
    th["similar"] = sorted([g for g in sim if len(g) > 1], key=lambda g: (idx[ex(g[0])], g[0]))
    (ROOT / "data/themes.json").write_text(json.dumps(th, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"{len(seq)}回・候補{len(cs)}問・本命{len(out['top'])}問。検証 {bt['from']}〜{bt['to']}（{bt['rounds']}回）："
          f"再出題{bt['reuse']}問のうち本命{bt['top']}問（本命は1回平均{bt['topN'] / bt['rounds']:.0f}問）。similar {len(th['similar'])}グループ")
    for s, k in out["top"].items():
        g, c, p = cs[k]; print(f"  {s}: {k}  {g}回前・{c}回出題・{p * 100:.0f}%")


if __name__ == "__main__":
    main()
