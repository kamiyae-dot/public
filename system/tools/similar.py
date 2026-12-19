"""電気通信システム用：ほぼ同じ問題の再出題グループを data/themes.json の "similar" に書き込む。
（共通の tools/similar.py は図の違いを見ないため、図だけが違う「図に示す回路において…」が同じ問題とみなされてしまう）

判定（2問とも別の回）：
  文の一致率（本文・空欄記号と空白を除く）≥ 0.8、または 本文＋選択肢の一致率 ≥ 0.8
  かつ、図がある問題は図も同じ（縮小した白黒画像の差が小さい）こと。
連鎖するものは1つのグループにまとめる。
usage: python3 system/tools/similar.py"""
import difflib, json, re, pathlib
from PIL import Image, ImageChops, ImageOps

ROOT = pathlib.Path(__file__).resolve().parent.parent
man = json.loads((ROOT / "data/exams.json").read_text(encoding="utf-8"))
stem, comb, imgs = {}, {}, {}
for e in man["exams"]:
    if not e.get("file"): continue
    d = json.loads((ROOT / e["file"]).read_text(encoding="utf-8"))
    for q in d["questions"]:
        for p in q["parts"]:
            k = f'{e["id"]}:{q["no"]}-{p["no"]}'
            stem[k] = re.sub(r"\{.\}|\s|\[\[img:.*?\]\]", "", p["intro"] + p["text"])
            comb[k] = re.sub(r"\{.\}|\s|\[\[img:.*?\]\]", "", p["intro"] + p["text"] + "".join(p.get("options") or []))
            imgs[k] = re.findall(r"\[\[img:(.*?)\]\]", p["text"])

def thumb(path):
    im = ImageOps.invert(Image.open(ROOT / path).convert("L"))
    im = im.crop(im.getbbox() or (0, 0, im.width, im.height))
    return im.resize((48, 48)), im.width / max(1, im.height)
TH = {}
def same_fig(a, b):
    if not imgs[a] and not imgs[b]: return True
    if bool(imgs[a]) != bool(imgs[b]): return False
    for x, y in zip(imgs[a], imgs[b]):
        tx = TH.setdefault(x, thumb(x)); ty = TH.setdefault(y, thumb(y))
        if abs(tx[1] - ty[1]) > 0.15 * max(tx[1], ty[1]): return False
        diff = sum(ImageChops.difference(tx[0], ty[0]).getdata()) / (48 * 48 * 255)
        if diff > 0.08: return False
    return True

keys = list(stem); parent = {k: k for k in keys}
def root(k):
    while parent[k] != k: parent[k] = parent[parent[k]]; k = parent[k]
    return k
r = lambda a, b: difflib.SequenceMatcher(None, a, b).ratio()
for i, a in enumerate(keys):
    for b in keys[i + 1:]:
        if a.split(":")[0] == b.split(":")[0]: continue
        if (r(stem[a], stem[b]) >= 0.8 or r(comb[a], comb[b]) >= 0.8) and same_fig(a, b):
            parent[root(a)] = root(b)
groups = {}
for k in keys: groups.setdefault(root(k), []).append(k)
sim = sorted(sorted(g) for g in groups.values() if len(g) > 1)
p = ROOT / "data/themes.json"; th = json.loads(p.read_text(encoding="utf-8")); th["similar"] = sim
p.write_text(json.dumps(th, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(sim), "groups,", sum(map(len, sim)), "parts")
