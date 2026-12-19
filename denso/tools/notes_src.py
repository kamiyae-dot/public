"""テーマの要点カード（data/notes.json）を書くための、優先順位と材料を出す。

使い方: python3 denso/tools/notes_src.py [--json]
  - 優先順位：テーマの配点 × 初出の割合（その小問と同じ問題が、それより前の22回のどの回にも無い）。
    配点は収録10回の小問で数える。上位40テーマで初出の点の約7割。
  - 材料：tools/.cache/notes_src/<テーマID>.txt（コミットしない）。
    穴埋めは正答を入れた完成文、正誤は正しい記述と誤りの記述（正答つき）。どちらも試験の公式の記述。
check_notes.py もこのファイルの material() を使って、カードの裏づけを確かめる。
"""
import json, sys, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
TOP = 40


def data():
    man = load("data/exams.json"); TH = load("data/themes.json")
    seq = [e["id"] for e in reversed(man["exams"]) if e.get("file")]
    HI = load("data/history.json") if (ROOT / "data/history.json").exists() else {"exams": [], "families": []}
    order = [e["id"] for e in HI["exams"]] + seq
    P = {e: i for i, e in enumerate(order)}
    fam_first = {}
    for g in HI["families"]:
        first = min(P[k.split(":")[0]] for k in g)
        for k in g: fam_first[k] = first
    parts = {}
    for ex in seq:
        d = load(f"data/{ex}.json")
        for q in d["questions"]:
            for p in q["parts"]:
                k = f"{ex}:{q['no']}-{p['no']}"
                parts[k] = dict(p, theme=TH["parts"][k], ex=ex, new=fam_first.get(k, P[ex]) == P[ex])
    return TH, parts


def rank(TH, parts):
    pts = collections.Counter(); new = collections.Counter()
    for k, p in parts.items():
        v = len(p["items"]) * p["points"]; pts[p["theme"]] += v; new[p["theme"]] += v * p["new"]
    ids = sorted(pts, key=lambda t: (-new[t], t))   # 配点 × 初出割合 ＝ 初出の点
    return ids, new


def material(p):
    """小問 p の公式の記述を (種類, 文) のリストで返す"""
    out = []; opts = p.get("options") or []
    fill = lambda s: s
    txt = (p.get("intro", "") + "\n" + p.get("text", "")).strip()
    items = p["items"]
    if opts == "@ABC" and len(items) == 1 and str(items[0]["answer"]).isdigit():
        # Ａ～Ｃ形式：正答の番号（ABC_OPTIONS の順）から、どの文が正しいかを決める
        true = ["Ａ", "Ｂ", "Ｃ", "ＡＢ", "ＡＣ", "ＢＣ", "ＡＢＣ", ""][int(items[0]["answer"]) - 1]
        if p.get("intro"): out.append(("前提", p["intro"]))
        for line in p.get("text", "").split("\n"):
            line = line.strip()
            if line[:1] in "ＡＢＣ" and line:
                out.append(("正しい記述" if line[0] in true else "誤りの記述", line[1:].strip()))
            elif line: out.append(("前提", line))
        return out
    sel = lambda it: opts[int(it["answer"]) - 1] if opts and str(it["answer"]).isdigit() and 0 < int(it["answer"]) <= len(opts) else str(it["answer"])
    if p.get("text") and "{" in p["text"]:
        t = txt
        for it in items: t = t.replace("{" + it["label"] + "}", f"［{sel(it)}］")
        out.append(("完成文", t))
    else:
        intro = p.get("intro", "")
        ok_is_answer = "正しいもの" in intro or "適切なもの" in intro
        wrong_is_answer = "誤っているもの" in intro or "誤りのもの" in intro or "適切でないもの" in intro or "不適切なもの" in intro
        if (ok_is_answer or wrong_is_answer) and len(items) == 1 and opts:
            a = int(items[0]["answer"]) - 1
            for i, o in enumerate(opts):
                good = (i == a) if ok_is_answer else (i != a)
                out.append(("正しい記述" if good else "誤りの記述", o))
            if p.get("text"): out.insert(0, ("前提", p["text"]))
        else:
            out.append(("問題", txt))
            for it in items: out.append(("正答", f"{it['label']}：{sel(it)}"))
    return out


def main():
    TH, parts = data()
    ids, new = rank(TH, parts)
    name = {t["id"]: t["name"] for t in TH["themes"]}
    total = sum(new.values()); top = ids[:TOP]
    cover = sum(new[t] for t in top) / total
    d = ROOT / "tools/.cache/notes_src"; d.mkdir(parents=True, exist_ok=True)
    for t in top:
        lines = [f"# {name[t]}（{t}）"]
        for k, p in parts.items():
            if p["theme"] != t: continue
            lines.append(f"\n## {k}")
            for kind, s in material(p): lines.append(f"【{kind}】\n{s}")
            for it in p["items"]: lines.append(f"（参考・既存の解説 {it['label']}）{it.get('exp', '')}")
        (d / f"{t}.txt").write_text("\n".join(lines), encoding="utf-8")
    if "--json" in sys.argv:
        print(json.dumps({"rank": ids, "top": top, "coverTop": round(cover, 3)}, ensure_ascii=False))
    else:
        for i, t in enumerate(top, 1): print(f"{i:2d} {t:12s} 初出{new[t]:3d}点 {name[t]}")
        print(f"上位{TOP}テーマで初出の点の {cover:.0%}（材料: {d}）")


if __name__ == "__main__":
    main()
