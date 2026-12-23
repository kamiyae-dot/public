"""過去問だけで合格点に届くかの試算：ある回を伏せて、それより前の収録回だけで勉強した人の得点を見積もる。

使い方: python3 rikugi-a/tools/simulate.py [--json 出力ファイル]
■ 各解答を3つに分ける（伏せた回より前の収録回とだけ比べる）
  same … 同じ問題のグループにあり、正しい選択肢の中身も同じ（答えを覚えていれば取れる）
  near … 同じグループだが、数値・問われる所・誤りの選択肢が違う（解き方が分かっていれば取れる）
  new  … 前の収録回に同じグループがない（当てずっぽうと同じ確率とみなす。テーマの知識は数えない）
■ 人の違いは「same / near を何割取れるか」の仮定で表す。実際の人の成績ではない。
"""
import json, sys, re, random, unicodedata, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
load = lambda p: json.loads((R / p).read_text(encoding="utf-8"))
MODELS = {"よく復習（同95・類85）": (.95, .85), "ふつう（同85・類65）": (.85, .65), "浅い（同70・類45）": (.70, .45), "丸暗記だけ（同90・類は勘）": (.90, None)}
PASS = 75
norm = lambda s: re.sub(r"[\s_^<>〔〕()（）{}|　]", "", unicodedata.normalize("NFKC", s)).replace("−", "-")

def setup():
    ids = [e["id"] for e in load("data/exams.json")["exams"]]; Q = {}
    for e in ids:
        for q in load(f"data/{e}.json")["questions"]: Q[f"{e}:{q['no']}-1"] = q
    return ids, Q, {k: g for g in load("tools/history.json")["families"] for k in g}

def answers(q):
    p = q["parts"][0]
    return [norm(i["text"][1:]) + str(i["answer"]) if "text" in i else norm(p["options"][i["answer"] - 1]) for i in p["items"]]

def classify(target, ids, Q, fam):
    """→ [(問の名前, 解答番号, 配点, 選択肢の数, same/near/new)]"""
    out = []
    for no in range(1, 26):
        k = f"{target}:{no}-1"; q = Q[k]; prev = [x for x in fam[k] if x in Q and x[:7] < target[:7]]
        seen = {a for x in prev for a in answers(Q[x])}; p = q["parts"][0]
        for i, a in enumerate(answers(q)): out.append((q["name"], i, p["points"], len(p["options"]), "same" if a in seen else "near" if prev else "new"))
    return out

def score(c, m, rnd):
    s = 0
    for _, _, pt, n, kind in c:
        r = {"same": m[0], "near": m[1], "new": None}[kind]; g = 1 / n
        s += pt * (rnd.random() < (g if r is None else r + (1 - r) * g))
    return s

def main():
    ids, Q, fam = setup(); out = {}
    for t in ids[:6]:
        c = classify(t, ids, Q, fam); n = sum(e[:7] < t[:7] for e in ids)
        pts = {k: sum(x[2] for x in c if x[4] == k) for k in ("same", "near", "new")}
        r = {"study": n, "points": pts}; print(f"\n{t}（前の{n}回で勉強） 同じ {pts['same']}点・類題 {pts['near']}点・初見 {pts['new']}点")
        for name, m in MODELS.items():
            rnd = random.Random(1); v = sorted(score(c, m, rnd) for _ in range(20000))
            r[name] = {"mean": round(sum(v) / len(v), 1), "p10": v[2000], "p90": v[18000], "pass": round(sum(x >= PASS for x in v) / len(v), 3)}
            print(f"  {name}: 平均 {r[name]['mean']}点（10〜90%の幅 {v[2000]}〜{v[18000]}） 合格 {r[name]['pass']:.0%}")
        out[t] = r
    if "--json" in sys.argv: pathlib.Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, ensure_ascii=False, indent=1))
if __name__ == "__main__": main()
