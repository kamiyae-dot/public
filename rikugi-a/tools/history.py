"""無線工学Aドリル：過去14年分の問題文を突き合わせ、「同じ問題」のグループを tools/history.json に書き出す。

使い方: cd <作業フォルダ> && python -I <repo>/rikugi-a/tools/history.py <作業フォルダ>
  作業フォルダの pdf/<回>.pdf（2012-07 以降。日本無線協会の公開 PDF）を読む。PyMuPDF が必要。
■ 同じ問題とみなす条件
  数字・記号を除いた問題文を3文字ずつに区切り、重なりが 55% 以上（A問題どうし・B問題どうし）。
  数値だけ変えた計算問題、「誤っているものを選べ」と「空欄を埋めよ」の入れ替えなどの類題も同じ問題に入る。
"""
import sys, os, re, json, glob, unicodedata, collections
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE / "extract"))
TH = 0.55

def run(f):
    from ex import load; from ex2 import regions; import fitz
    d, o = load(f); R = {}
    for q, pi, p, cs, dr, b in regions(o):
        cc = sorted([c for c in cs if b.contains(fitz.Point(c[4][0] + 1, c[4][1] - 3))], key=lambda c: (round(c[4][1] / 3), c[1].x0))
        R[q] = re.sub(r"\s", "", unicodedata.normalize("NFKC", "".join(c[0] for c in cc)))
    return os.path.basename(f)[:-4], R

def shingles(t):
    s = re.sub(r"[\W_\d□]+", "", t); return frozenset(s[j:j + 3] for j in range(len(s) - 2))

if __name__ == "__main__":
    os.chdir(sys.argv[1])
    fs = [f for f in sorted(glob.glob("pdf/20*.pdf")) if "kaitou" not in f and os.path.basename(f)[:7] >= "2012-07"]
    with ProcessPoolExecutor(4) as e: H = dict(e.map(run, fs))
    bad = [k for k, R in H.items() if len(R) != 25]; assert not bad, bad
    Q = [(k, q, shingles(t)) for k, R in H.items() for q, t in R.items()]
    par = list(range(len(Q)))
    def f(i):
        while par[i] != i: i = par[i]
        return i
    for i in range(len(Q)):
        for j in range(i):
            a, b = Q[i][2], Q[j][2]
            if Q[i][1][0] == Q[j][1][0] and len(a & b) >= TH * len(a | b): par[f(i)] = f(j)
    C = collections.defaultdict(list)
    no = lambda q: int(q[1:]) + (20 if q[0] == "B" else 0)
    for i, (k, q, _) in enumerate(Q): C[f(i)].append(f"{k}:{no(q)}-1")
    (HERE / "history.json").write_text(json.dumps({"exams": list(H), "families": list(C.values())}, separators=(",", ":")))
    print(len(H), "回", len(Q), "問 →", len(C), "グループ")
