"""要点カード：src/notes.txt を検査して data/notes.json を作る。

使い方: python3 rikugi-a/tools/check_notes.py   問題があれば一覧を出して終了コード1（data/notes.json は変えない）。
- 要点5〜9行、ひっかけ1〜3行、1行は記号を除いて75字以内。根拠の問題があり、その問題が同じテーマ
- 裏づけ：行の数値と英字の用語が、根拠の問題の正答入りの文か解説に出てくる（補足「+」と、ひっかけの誤りの文は除く）
"""
import json, re, sys, unicodedata, notes_src as n
TOKEN = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?|[A-Za-z]{2,}")
flat = lambda s: re.sub(r"[_^]?<|>", "", re.sub(r"frac<(.*?)\|(.*?)>", r"\1/\2", unicodedata.normalize("NFKC", s)))
def main():
    TH, Q = n.data(); part = TH["parts"]; names = {t["id"] for t in TH["themes"]}
    D, errs, tid = {"order": [], "themes": {}}, [], None
    for i, l in enumerate((n.R / "src/notes.txt").read_text(encoding="utf-8").splitlines(), 1):
        if l.startswith("# "):
            tid = l[2:].strip(); D["order"].append(tid); D["themes"][tid] = {"points": [], "traps": []}
            if tid not in names: errs.append(f"{i}: テーマ {tid} が無い")
            continue
        if not tid or not l.strip(): continue
        kind, (body, at, src) = l[0], l[2:].rpartition(" @"); src = [f"{s}-1" for s in src.split()]
        if kind not in "-+x" or not at or not src: errs.append(f"{i}: 書き方が違う"); continue
        bad = [s for s in src if part.get(s) != tid]
        if bad: errs.append(f"{i}: 根拠 {bad} がこのテーマに無い"); continue
        ts = body.split(" => ") if kind == "x" else [body]
        if len(ts) != (2 if kind == "x" else 1): errs.append(f"{i}: 「誤り => 正しくは」の形でない"); continue
        for t in ts:
            if len(flat(t)) > 75: errs.append(f"{i}: 長い（{len(flat(t))}字）")
            if t.count("<") != t.count(">"): errs.append(f"{i}: < > の数が合わない")
        if kind != "+":
            mat = flat("\n".join("\n".join(n.material(Q[s])) for s in src))
            for tok in TOKEN.findall(flat(ts[-1])):
                if not re.search(r"(?<![\d.])" + re.escape(tok) + r"(?![\d])" if tok[0].isdigit() else re.escape(tok), mat): errs.append(f"{i}: 「{tok}」が根拠に無い — {ts[-1][:50]}")
        c = D["themes"][tid]
        if kind == "x": c["traps"].append({"wrong": ts[0], "right": ts[1], "src": src})
        else: c["points"].append({"t": body, "src": src, **({"note": True} if kind == "+" else {})})
    for t, c in D["themes"].items():
        if not 5 <= len(c["points"]) <= 9 or not 1 <= len(c["traps"]) <= 3: errs.append(f"{t}: 要点{len(c['points'])}行・ひっかけ{len(c['traps'])}行")
    if len(set(D["order"])) != len(D["order"]): errs.append("テーマが重なっている")
    print("\n".join(["NG " + e for e in errs] or ["検査OK"]), f"\n{len(D['order'])}枚・要点{sum(len(c['points']) for c in D['themes'].values())}行・ひっかけ{sum(len(c['traps']) for c in D['themes'].values())}行")
    if errs: sys.exit(1)
    (n.R / "data/notes.json").write_text(json.dumps(D, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
main()
