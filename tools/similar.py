"""過去問のうち、ほぼ同じ文面で再出題された小問のグループを data/themes.json の "similar" に書き込む。
新しい回を追加して themes.json の parts を更新したあとに実行する。

usage: python3 tools/similar.py [リポジトリのフォルダ（省略時はカレント）]

判定：設問文・本文・選択肢をつなげた文字列（空白・空欄記号を除く）の一致率が 0.8 以上なら同じ問題とみなし、
連鎖するものは1つのグループにまとめる。"""
import difflib, json, os, re, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
TH = 0.8

man = json.load(open(os.path.join(ROOT, "data/exams.json"), encoding="utf-8"))
themes_path = os.path.join(ROOT, "data/themes.json")
themes = json.load(open(themes_path, encoding="utf-8"))

text = {}
for e in man["exams"]:
    if not e.get("file"):
        continue
    d = json.load(open(os.path.join(ROOT, e["file"]), encoding="utf-8"))
    for q in d["questions"]:
        for p in q["parts"]:
            body = p["intro"] + p.get("text", "") + "".join(p.get("options") or [])
            text[f'{e["id"]}:{q["no"]}-{p["no"]}'] = re.sub(r"\{.\}|\s", "", body)

keys = list(text)
parent = {k: k for k in keys}
def root(k):
    while parent[k] != k:
        parent[k] = parent[parent[k]]
        k = parent[k]
    return k

for i, a in enumerate(keys):
    for b in keys[i + 1:]:
        if a.split(":")[0] == b.split(":")[0]:
            continue
        la, lb = len(text[a]), len(text[b])
        if min(la, lb) < 0.5 * max(la, lb):
            continue
        sm = difflib.SequenceMatcher(None, text[a], text[b], autojunk=False)
        if sm.quick_ratio() >= TH and sm.ratio() >= TH:
            parent[root(a)] = root(b)

order = {e["id"]: i for i, e in enumerate(reversed(man["exams"]))}
groups = {}
for k in keys:
    groups.setdefault(root(k), []).append(k)
similar = sorted(
    (sorted(g, key=lambda k: order[k.split(":")[0]]) for g in groups.values() if len(g) > 1),
    key=lambda g: (order[g[0].split(":")[0]], g[0]),
)
themes["similar"] = similar
with open(themes_path, "w", encoding="utf-8") as f:
    json.dump(themes, f, ensure_ascii=False, indent=1)
    f.write("\n")
print(f"{len(similar)} groups, {sum(len(g) for g in similar)} parts")
