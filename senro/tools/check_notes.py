"""data/notes.json（テーマの要点カード）を検査する。

使い方: python3 senro/tools/check_notes.py   問題があれば一覧を出して終了コード1。
- テーマIDが themes.json にある・order がカードのあるテーマと一致
- 要点 5〜8行・1行60字以内、ひっかけ 0〜4行（誤り・正しくは とも60字以内）
- 各行に根拠キー（収録回の小問キー）が1つ以上あり、その小問がそのテーマ
- 裏づけ：行の数値と英字の用語が、根拠の小問の公式の記述（notes_src.material）に現れる（note: true の補足行は除く）
"""
import json, re, sys, unicodedata, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import notes_src

ROOT = notes_src.ROOT
N = lambda s: unicodedata.normalize("NFKC", s)
TOKEN = re.compile(r"\d+(?:\.\d+)?|[A-Za-z][A-Za-z\-]*[A-Za-z]")


def main():
    TH, parts = notes_src.data()
    names = {t["id"] for t in TH["themes"]}
    D = json.loads((ROOT / "data/notes.json").read_text(encoding="utf-8"))
    errs = []
    if set(D["order"]) != set(D["themes"]) or len(D["order"]) != len(set(D["order"])):
        errs.append("order がカードのあるテーマと一致しない")
    mat = {k: N("\n".join(s for _, s in notes_src.material(p))).replace("[", "").replace("]", "") for k, p in parts.items()}

    def line(tid, where, text, src, note=False):
        if not text or len(text) > 60: errs.append(f"{tid} {where}: 60字以内でない（{len(text)}字）")
        if not src: errs.append(f"{tid} {where}: 根拠キーが無い"); return
        for k in src:
            if k not in parts: errs.append(f"{tid} {where}: 根拠 {k} が無い"); return
            if parts[k]["theme"] != tid: errs.append(f"{tid} {where}: 根拠 {k} は別テーマ（{parts[k]['theme']}）")
        if note: return
        body = "\n".join(mat[k] for k in src)
        for tok in TOKEN.findall(N(text)):
            if tok not in body: errs.append(f"{tid} {where}: 「{tok}」が根拠の記述に無い")

    for tid, c in D["themes"].items():
        if tid not in names: errs.append(f"{tid}: themes.json に無い"); continue
        pts, trs = c.get("points", []), c.get("traps", [])
        if not 5 <= len(pts) <= 8: errs.append(f"{tid}: 要点が{len(pts)}行（5〜8行）")
        if len(trs) > 4: errs.append(f"{tid}: ひっかけが{len(trs)}行（0〜4行）")
        for i, p in enumerate(pts, 1): line(tid, f"要点{i}", p["t"], p.get("src"), p.get("note", False))
        for i, t in enumerate(trs, 1):
            line(tid, f"ひっかけ{i}（誤）", t["wrong"], t.get("src"))
            line(tid, f"ひっかけ{i}（正）", t["right"], t.get("src"), t.get("note", False))
    for e in errs: print("NG", e)
    print(f"{'FAIL' if errs else 'PASS'}: {len(D['themes'])} themes, {len(errs)} problems")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
