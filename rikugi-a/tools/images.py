"""PDF から、画面に出す図（img/）と「原本を見る」の画像（img/src/）を切り出す。

使い方: python3 rikugi-a/tools/images.py <作業フォルダ>
  作業フォルダには pdf/<回>.pdf と、extract/ex3.py が書き出した out/<回>/meta.json・<問>.webp を置く（PyMuPDF と Pillow が必要）。
図の範囲は meta.json の figs。figs.json の5番目の値は、図に混ざる本文を白く塗る範囲。
"""
import json, shutil, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pymupdf
from PIL import Image, ImageDraw
R = Path(__file__).resolve().parent.parent
DPI = 180

def run(a):
    W, k, masks = a; S = DPI / 72; n = {}
    meta = json.loads((W / "out" / k / "meta.json").read_text()); doc = pymupdf.open(W / "pdf" / f"{k}.pdf")
    for q, m in meta["q"].items():
        shutil.copyfile(W / "out" / k / f"{q.lower()}.webp", R / "img/src" / f"{k}-{q.lower()}.webp")
        fg = m["figs"]; page = doc[m["page"]]
        for j, b in enumerate(fg):
            r = pymupdf.Rect(b); px = page.get_pixmap(dpi=DPI, clip=r, colorspace="gray")
            im = Image.frombytes("L", (px.width, px.height), px.samples)
            for x in (masks.get(q, [])[j][4:] if j < len(masks.get(q, [])) else []):
                ImageDraw.Draw(im).rectangle([(x[0] - r.x0) * S, (x[1] - r.y0) * S, (x[2] - r.x0) * S, (x[3] - r.y0) * S], fill=255)
            im = im.quantize(8).convert("L")
            f = f"img/{k}-{q.lower()}{'' if len(fg) == 1 else '-%d' % (j + 1)}.webp"
            im.save(R / f, lossless=True, method=4); n[f] = [im.width, im.height]
    return k, n

if __name__ == "__main__":
    W = Path(sys.argv[1]); (R / "img/src").mkdir(parents=True, exist_ok=True)
    F = json.loads((Path(__file__).parent / "figs.json").read_text())
    ks = [e["id"] for e in json.loads((R / "data/exams.json").read_text())["exams"]]
    size = {}
    with ProcessPoolExecutor(4) as e:
        for k, n in e.map(run, [(W, k, F.get(k, {})) for k in ks]): print(k, len(n)); size.update(n)
    (Path(__file__).parent / "sizes.json").write_text(json.dumps(size, separators=(",", ":")))   # build.py が data/<回>.json に入れる
