#!/usr/bin/env python3
"""言い換えひっかけのペアを作る → data/pairs.json

収録10回の正誤問題（4択・A〜C）の記述を1文ずつ取り出し、よく似ているのに正誤が逆の組を集める。
違う言葉（DIFF）は語の単位で印を付け、「誤」の側の解説を添える。
使い方: python3 senro/tools/pairs.py        作り直す
        python3 senro/tools/pairs.py --list  組の一覧を表示（目で確認する用）
"""
import difflib, json, re, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RATIO = 0.60                 # これ以上似ていれば「言い換え」とみなす
CIRC = "①②③④⑤⑥⑦⑧⑨⑩"
ABC = ["A", "B", "C", "AB", "AC", "BC", "ABC", ""]
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
nk = lambda s: unicodedata.normalize("NFKC", s)
norm = lambda s: re.sub(r"[\s、。,.・()「」]", "", nk(s))
# 目で確認して外した組（"誤のキー|正のキー"）と、解説を書き直した記述
EXCLUDE = {"r03-2:4-3#2|r05-2:4-4#2"}   # 論点が違う
_TAPE = "ＬＷＳなどの無外装ケーブルも、外装ケーブルと「同等の」耐水圧強度を持ちます。見分けるのは耐水圧強度の部分です。"
WHY = {
    "r03-2:4-2#4": _TAPE, "r07-1:4-3#2": _TAPE,
    "r08-1:6-4#4": "不適合品や初期故障品を見つけて取り除く試験は「スクリーニング試験」です。",
    "r08-1:6-4#5": "使用時に予想される環境やストレスを課す試験は「シミュレーション試験」です。「加速試験」は、期間を短縮するためにストレスを上げる試験です。",
}


def part_why(exp, i, abc):
    """解説から、その記述についての文だけを取り出す（無ければ空）"""
    mark = "ＡＢＣ"[i] if abc else CIRC[i]
    m = re.search(rf"(?:^|[\n。])\s*[①-⑩Ａ-Ｃ・、]*{mark}[①-⑩Ａ-Ｃ・、]*[：:](.+?)(?=\n|\s*[①-⑩][：:]|\s*[Ａ-Ｃ][：:]|$)", exp)
    if m: return m.group(1).strip()
    m = re.search(rf"{mark}が(?:誤り|正しい)[^。]*。(.+?)(?=\n|[①-⑩][：:]|$)", exp, re.S)
    return m.group(1).strip() if m else ""


def statements():
    out = []
    for e in reversed([x["id"] for x in load("data/exams.json")["exams"] if x.get("file")]):
        for q in load(f"data/{e}.json")["questions"]:
            for p in q["parts"]:
                if len(p["items"]) != 1: continue
                it, o, intro = p["items"][0], p.get("options"), nk(p.get("intro", ""))
                if "[[img" in intro + p.get("text", ""): continue     # 図が違えば正誤も変わる
                a, part, exp = it["answer"] - 1, f"{e}:{q['no']}-{p['no']}", it.get("exp", "")
                if o == "@ABC":
                    ls = [l.strip() for l in p["text"].split("\n") if l.strip()[:1] in ("Ａ", "Ｂ", "Ｃ")]
                    rows = [(l[1:].strip(), "ABC"[i] in ABC[a]) for i, l in enumerate(ls)]
                elif "正しいもの" in intro: rows = [(x, i == a) for i, x in enumerate(o)]
                elif "誤っているもの" in intro: rows = [(x, i != a) for i, x in enumerate(o)]
                else: continue
                for i, (t, ok) in enumerate(rows):
                    out.append({"k": f"{part}#{i + 1}", "exam": e, "part": part, "t": re.sub("[〔〕]", "", t), "ok": ok, "why": part_why(exp, i, o == "@ABC"), "exp": exp, "n": norm(t)})
    return out


def tokens(s): return re.findall(r"[ァ-ヶーｦ-ﾟ]+|[一-龥々]+|[A-Za-zＡ-Ｚａ-ｚ]+|[0-9０-９.．,，]+|[ぁ-ん]+|\s+|.", s)


def diff(a, b):
    """2文の違う所に印。戻り値 ([[文字列, 違うか]], 同)"""
    A, B = tokens(a), tokens(b)
    sm = difflib.SequenceMatcher(None, [nk(x) for x in A], [nk(x) for x in B], autojunk=False)
    minor = lambda x: re.fullmatch(r"[ぁ-ん\s、。,.・，．「」｢｣]{0,4}", x) and "な" not in x   # 助詞だけの違いには印を付けない
    def put(L, s, f):
        if not s: return
        if L and L[-1][1] == f: L[-1][0] += s
        else: L.append([s, f])
    ra, rb = [], []
    for tag, i, j, k, l in sm.get_opcodes():
        f = 0 if tag == "equal" or (minor("".join(A[i:j])) and minor("".join(B[k:l]))) else 1
        put(ra, "".join(A[i:j]), f); put(rb, "".join(B[k:l]), f)
    return ra, rb


def build():
    S = statements(); F = {}; out = []
    T = [s for s in S if s["ok"]]
    for s in S:
        if not s["ok"]: F[s["n"]] = s            # 同じ文は新しい回を残す
    for f in reversed(list(F.values())):         # 新しい回から
        best = None
        for t in T:
            if t["part"] == f["part"]: continue
            m = difflib.SequenceMatcher(None, f["n"], t["n"], autojunk=False)
            if m.real_quick_ratio() < RATIO or m.quick_ratio() < RATIO: continue
            r = m.ratio()
            if RATIO <= r and (best is None or r >= best[0]): best = (r, t)
        if not best: continue
        t = best[1]; key = f"{f['k']}|{t['k']}"
        if key in EXCLUDE: continue
        if any(o["_ok"] == t["k"] and difflib.SequenceMatcher(None, o["_n"], f["n"], autojunk=False).ratio() >= 0.85 for o in out): continue
        a, b = diff(f["t"], t["t"])
        out.append({"id": f["k"], "ng": {"part": f["part"], "seg": a}, "ok": {"part": t["part"], "seg": b},
                    "why": WHY.get(f["k"]) or f["why"] or f["exp"], "_key": key, "_ok": t["k"], "_n": f["n"], "_r": best[0]})
    return out


def main():
    P = build()
    if "--list" in sys.argv:
        m = lambda seg: "".join(f"【{s}】" if f else s for s, f in seg)
        for i, p in enumerate(P): print(f"\n{i} {p['_key']} {p['_r']:.2f}\n誤 {m(p['ng']['seg'])}\n正 {m(p['ok']['seg'])}\n解 {p['why'][:170]}")
        return
    P = [{k: v for k, v in p.items() if k[0] != "_"} for p in P]
    (ROOT / "data/pairs.json").write_text(json.dumps({"schema": 1, "pairs": P}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(P)} pairs")


if __name__ == "__main__": main()
