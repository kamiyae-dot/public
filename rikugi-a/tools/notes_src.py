"""要点カードの材料：テーマごとに、過去問へ正答を入れた文・正しい記述・解説を書き出す。

使い方: python3 rikugi-a/tools/notes_src.py <出力フォルダ> [テーマid …]   （出力は作業用。コミットしない）
"""
import json, re, sys, pathlib
R = pathlib.Path(__file__).resolve().parent.parent
load = lambda p: json.loads((R / p).read_text(encoding="utf-8"))
def data():
    TH = load("data/themes.json"); Q = {}
    for e in load("data/exams.json")["exams"]:
        for q in load(f"data/{e['id']}.json")["questions"]: Q[f"{e['id']}:{q['no']}-1"] = q
    return TH, Q
def material(q):
    """正答を入れた問題文・選択肢（誤りを選ぶ問題は誤りに×）・解説"""
    p = q["parts"][0]; t = p["text"]; its = p["items"]; out = []
    if len(its) == 1:
        a = p["options"][its[0]["answer"] - 1]
        if re.search(r"\{[A-E]\}", t):
            for l, v in zip("ABCDE", a.split("｜")): t = t.replace("{%s}" % l, f"【{v}】")
        else: out = [("× " if "誤っている" in t and i == its[0]["answer"] - 1 else "◎ " if i == its[0]["answer"] - 1 else "・ ") + o for i, o in enumerate(p["options"]) if "誤っている" in t or i == its[0]["answer"] - 1]
    elif "text" in its[0]: out = [("○ " if i["answer"] == 1 else "× ") + i["text"] for i in its]
    else:
        for i in its: t = t.replace("{%s}" % i["label"], f"【{p['options'][i['answer'] - 1]}】")
    t = re.sub(r"\[\[img:.*?\]\]", "", t)
    return [t.strip(), *out, *[f"解 {i['label']} {i['exp']}" for i in its]]
if __name__ == "__main__":
    TH, Q = data(); O = pathlib.Path(sys.argv[1]); fam = {k: i for i, g in enumerate(load("tools/history.json")["families"]) for k in g}
    for t in TH["themes"]:
        if len(sys.argv) > 2 and t["id"] not in sys.argv[2:]: continue
        s, seen = f"# {t['id']} {t['name']}\n", {}
        for k in (k for k in Q if TH["parts"].get(k) == t["id"]):
            m = "\n".join(material(Q[k])); f = fam[k]
            if f in seen: s += f"\n## {k}（{seen[f]} と同じ問題・類題）正答 " + " ".join(l for l in material(Q[k])[1:] if l[0] in "◎×")[:300] + "\n"
            else: seen[f] = k; s += f"\n## {k}\n{m}\n"
        (O / f"{t['id']}.txt").write_text(s, encoding="utf-8")
