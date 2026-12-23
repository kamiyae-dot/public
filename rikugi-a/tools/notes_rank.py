"""要点カードを作る効果が大きいテーマを選ぶ。

使い方: python3 rikugi-a/tools/notes_rank.py [件数]   ／   --backtest で選び方の当たり具合
■ 点の付け方（1回の試験で、そのテーマから「丸暗記では取れない点」が何点出るかの見込み）
  直近10回の各問を、それより前の収録回とだけ比べて same / near / new に分け（simulate.py と同じ）、near と new の配点をテーマごとに合計して回数で割る。
  枚数は、過去の回を伏せた答え合わせ（--backtest）で決めた：20枚40%・30枚47%・40枚52%・50枚58%。作る手間と見合う30枚にした。
  次回の出やすさ（forecast.json の再出題の見込みをテーマで合わせたもの）を掛け合わせて並べる。
"""
import sys, collections, simulate as s
def rank():
    ids, Q, fam = s.setup(); TH = s.load("data/themes.json"); name = {t["id"]: t for t in TH["themes"]}; fc = s.load("data/forecast.json")
    P = collections.defaultdict(lambda: 1.0)
    done = set()
    for k in TH["parts"]:   # 同じ問題のグループは1回だけ数える
        g = fam[k][0]
        if g in done: continue
        done.add(g); w = next((x for x in fc["parts"][k]["why"] if "見込み" in x), "0%"); P[TH["parts"][k]] *= 1 - int("".join(c for c in w if c.isdigit())) / 100
    ex = ids[:10]; pt = collections.defaultdict(collections.Counter); n = collections.Counter()
    for t in ids:
        for no in {k.split(":")[1] for k in TH["parts"] if k.startswith(t + ":")}: n[TH["parts"][f"{t}:{no}"]] += 1
    for t in ex:
        for i, (nm, _, p, _, kind) in enumerate(s.classify(t, ids, Q, fam)):
            no = int(nm[2:]) + (20 if nm[0] == "B" else 0); pt[TH["parts"][f"{t}:{no}-1"]][kind] += p
    out = []
    for th in name:
        c = pt[th]; need = (c["near"] + c["new"]) / len(ex); p = 1 - P[th]
        out.append({"id": th, "name": name[th]["name"], "topic": name[th]["topic"], "n": n[th], "near": c["near"], "new": c["new"], "same": c["same"], "p": p, "score": (need + 5 * p * ((c["near"] + c["new"] + 2.5) / (sum(c.values()) + 5))) / 2})
    return sorted(out, key=lambda x: -x["score"])
def backtest(k=30, m=6):
    """直近m回を1回ずつ伏せ、それより前の回だけで選んだ上位kテーマに、伏せた回の近い問題・初見の点が何点入るか"""
    ids, Q, fam = s.setup(); part = s.load("data/themes.json")["parts"]; out = []
    th = lambda t, nm: part[f"{t}:{int(nm[2:]) + (20 if nm[0] == 'B' else 0)}-1"]
    need = {t: [(th(t, r[0]), r[2]) for r in s.classify(t, ids, Q, fam) if r[4] != "same"] for t in ids[:-3]}
    for i, t in enumerate(ids[:m]):
        c = collections.Counter()
        for u in ids[i + 1:-3]:
            for a, p in need[u]: c[a] += p
        names = {t_["id"] for t_ in s.load("data/themes.json")["themes"]}; cut = sorted((c[a] for a in names), reverse=True)[k - 1]
        above = sum(c[a] > cut for a in names); share = (k - above) / sum(c[a] == cut for a in names)   # 境目の同点は、選ばれる割合で数える
        out.append((t, sum(p * (1 if c[a] > cut else share if c[a] == cut else 0) for a, p in need[t]), sum(p for _, p in need[t])))
    return out
if __name__ == "__main__":
    if sys.argv[1:] == ["--backtest"]:
        for k in (20, 30, 40, 50): r = backtest(k); print(f"{k}テーマ: {sum(x[1] for x in r) / sum(x[2] for x in r):.0%}")
        for t, h, n in backtest(): print(f"{t}: 類題・初見{n}点のうち、選んだ30テーマから{h:.0f}点（{h / n:.0%}）")
        sys.exit()
    r = rank(); tot = sum(x["near"] + x["new"] for x in r); cum = 0
    for i, x in enumerate(r[:int(sys.argv[1]) if len(sys.argv) > 1 else 40], 1):
        cum += x["near"] + x["new"]; print(f"{i:2} {x['id']:4} {x['topic']:4} {x['name'][:26]:28} 出題{x['n']:2} 類題{x['near']:3} 初見{x['new']:3} 同じ{x['same']:3} 次回{x['p']:.0%} 点{x['score']:.2f} 累計{cum / tot:.0%}")
