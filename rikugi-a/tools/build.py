"""元データ（src/）と PDF から取り出した下書き（work/<回>/meta.json）を合わせて data/<回>.json を作る。

使い方: python3 rikugi-a/tools/build.py <extract.py の出力フォルダ> [回]
書式（src/<回>.txt）:
  @A1 分野 テーマ名 / =|回 問（解説・分野・テーマを使い回す） / T|問題文 / O|選択肢（1行1つ） / S|置換 旧=>新
  X|下付きに直す記号の並び
  E|解説（B問題は「ア 」〜「オ 」で始まる5行） / V|要確認の理由
正答は公式の正答PDFから読み取った値（meta.json の ans）だけを使う。
"""
import json, re, sys, shutil
from pathlib import Path
R = Path(__file__).resolve().parent.parent
ORDER = ["A%d" % i for i in range(1, 21)] + ["B%d" % i for i in range(1, 6)]
LAB = "アイウエオ"
TOPICS = ["am", "dig", "rx", "net", "bc", "nav", "pwr", "mea"]

# Word の数式フォント（Cambria Math）の文字は、PDF から取り出すと別の文字に化けるので戻す
_M = {**{chr(0x0BD4 + i): chr(97 + i) for i in range(26)}, **{chr(0x0B5F + i): chr(97 + i) for i in range(26)},
      **{chr(0x0B45 + i): chr(65 + i) for i in range(26)}, **{chr(0x0BBA + i): chr(65 + i) for i in range(26)},
      **{chr(0x0B34 + i): str(i) for i in range(10)}, "ି": "－", "ୀ": "=", "ା": "＋", "గ": "π", "ሺ": "(", "ሻ": ")", "ሼ": "{", "ሽ": "}",
      "൫": "(", "൯": ")", "ሾ": "[", "ሿ": "]", "ൎ": "≒", "෍": "Σ", "∑": "Σ", "൛": "{", "ൟ": "}", "ൗ": "/", "ℎ": "h", "௝": "j", "ఠ": "ω", "ห": "|", "ൌ": "=", "൅": "＋", "െ": "－", "൏": "<", "൑": "≦", "ඥ": "√", "∆": "Δ", "ൈ": "×"}
_MT = str.maketrans(_M)

def norm(t):
    t = t.translate(_MT)
    t = re.sub(r"(?<![A-Za-z0-9_<])([fRIPEV])([1-5])(?![\d.A-Za-z])", r"\1_<\2>", t)
    t = t.replace("⁄", "/").replace("･", "・").replace("−", "－")
    t = re.sub(r"([A-Z]_<\w+>)N/ ?_<0>", r"\1/N_<0>", t)
    t = t.replace("ωt_<c>", "ω_<c>t").replace("−", "－")
    t = re.sub(r"\{\}\s*", "□□□　", t)
    t = re.sub(r"[・…]{4,}\s*", "　……", t)
    t = re.sub(r"・{3}([①-⑨])", r"　……\1", t)
    return t

# 下付き文字が普通の文字として取り出された記号（最後にまとめて直す）
_SUB = "fc fm fd fu fp fS fs fO fo f0 fi fIF fSP fref fz fH fL fN fSTD t0 t1 t2 N1 N2 N0 T1 T2 Ei Er Eo Vo VO Vi VS Vn VR Po PO Pi ir IDC To Te Tc Tr1 Tr2 Tr3 IL ma Dz DZ TP TN PDCe PDCf ηe ηf ηT ωc ωm ωs GP GB GC FB FC LA ei eo Pm R0 Z0".split()
_SUBR = re.compile(r"(?<![A-Za-z_])(?<!_<)(?<!\^<)(" + "|".join(sorted(map(re.escape, _SUB), key=len, reverse=True)) + r")(?![A-Za-z0-9>])")
def tidy(t):
    t = re.sub(r"(?<![A-Za-z_])(ωc|fc|fm|ma)(?=[tA](?![A-Za-z]))", lambda m: f"{m[1][0]}_<{m[1][1:]}>", t)
    t = t.replace("( f_<", "(f_<").replace("(f )", "(f)")   # PDFの字間の空き
    t = _SUBR.sub(lambda m: f"Tr_<{m[1][2:]}>" if m[1][:2] == "Tr" else f"{m[1][0]}_<{m[1][1:]}>", t)
    t = re.sub(r"(\[\[.*?\]\]|[_^]<[^<>]*>)|( ?)([=+])( ?)", lambda m: m[1] or {"=": "＝", "+": "＋"}[m[3]], t)
    return t

def read_src(k):
    out, cur, key = {}, None, None
    for ln in (R / "src" / f"{k}.txt").read_text().split("\n"):
        m = re.match(r"^@([AB]\d+)\s*(\S*)\s*(.*)$", ln)
        if m:
            cur = out.setdefault(m[1], {"topic": m[2], "theme": m[3].strip()}); key = None; continue
        m = re.match(r"^([TOSEVXDZ=])\|(.*)$", ln)
        if m: key = m[1]; cur[key] = m[2]; continue
        if key and ln.strip(): cur[key] += "\n" + ln
    return out

def plain(s): return re.sub(r"[\s_^<>〔〕()（）{}|　]", "", norm(s)).replace("frac", "").replace("－", "-")

def build(k, W, done, warn):
    meta = json.loads((W / k / "meta.json").read_text()); src = read_src(k)
    ex = {"id": k, "questions": []}
    for i, q in enumerate(ORDER):
        s = src.get(q)
        if not s: warn.append(f"{k} {q}: 元データなし"); continue
        m, ans = meta["q"][q], meta["ans"][q]
        text = norm(s["T"] if "T" in s else m["text"]).strip("\n")
        opts = [norm(o) for o in (s["O"].strip("\n").split("\n") if "O" in s else m["opts"])]
        for x in s.get("X", "").split():   # 下付きになっていない記号（例 Ri → R_<i>）
            r = re.compile(r"(?<![A-Za-z_<])%s(?![A-Za-z0-9>])" % re.escape(x))
            if not r.search(text) and not any(r.search(o) for o in opts): warn.append(f"{k} {q}: 記号なし {x}")
            text = r.sub(f"{x[0]}_<{x[1:]}>", text); opts = [r.sub(f"{x[0]}_<{x[1:]}>", o) for o in opts]
        for r in s.get("S", "").split("\n"):
            if "=>" not in r: continue
            a, b = r.split("=>"); a = norm(a).replace("\\n", "\n")
            if a not in text and not any(a in o for o in opts): warn.append(f"{k} {q}: 置換なし {a}")
            text = text.replace(a, b.replace("\\n", "\n")); opts = [o.replace(a, b) for o in opts]
        text = re.sub(r"(?m)^\?\?(?=[A-Za-z|｜][^？]{0,70} ?[＝=≒])", "", text)
        if "D" in s: text = "\n".join(l for l in text.split("\n") if not l.startswith("??") and not re.search(r"[\u0900-\u0dff]", l))   # D| 図の中の文字などの不要行を捨てる
        text = "\n".join(l for l in text.split("\n") if l.strip() and l.strip() not in ("??", "??□□□"))
        if "??" in text: warn.append(f"{k} {q}: 未整理の行 {[l for l in text.split(chr(10)) if '??' in l]}")
        z = [norm(x).strip() for x in s.get("Z", "").split("\n") if x.strip()]   # Z| 消す行（完全一致）
        text = "\n".join(l for l in text.split("\n") if l.strip() not in z)
        text, opts = tidy(text), [tidy(o) for o in opts]
        exp, topic, theme = s.get("E", "").strip(), s["topic"], s["theme"]
        ref = None
        if "=" in s:
            rk, rq = s["="].split(); ref = done[rk][rq]
            exp = exp or ref["E"]; topic = topic or ref["topic"]; theme = theme or ref["theme"]
        text = re.sub(r"\n(\(\d\)(?:と同様|式|の|で|に|より|から))", r"\1", text)
        text = re.sub(r"([①-⑥])(?=\(\d\))", r"\1\n", text)
        text = re.sub(r"。\((\d)\)(?![と式の])", r"。\n(\1) ", text)
        text = text.replace("e^<－jωt>s", "e^<－jωt_<s>>").replace("log10{", "log_<10>{")   # PDFで段がずれる添字
        text = re.sub(r"[ 　]+(?=\n|$)", "", re.sub(r"(?m)^(\(\d+\))\s*", r"\1 ", text))
        if q[0] == "A" and not re.search(r"\{[A-E]\}", text): opts = [o.replace("｜", "，　") for o in opts]
        nf = len(m["figs"])
        for j in range(nf):
            tag = f"[[F{j+1}]]"; img = f"[[img:img/{k}-{q.lower()}{'' if nf == 1 else '-%d' % (j+1)}.webp]]"
            text = text.replace(tag, img) if tag in text else text + "\n" + img
        qo = {"no": i + 1, "name": q[0] + "-" + q[1:], "subtotal": 5, "src": f"img/src/{k}-{q.lower()}.webp"}
        items = []
        if q[0] == "A":
            if len(opts) != 5: warn.append(f"{k} {q}: 選択肢 {len(opts)}")
            items = [{"label": "答", "answer": ans, "topic": topic, "exp": exp}]; pts = 5
            chk = [plain(opts[ans - 1])] if len(opts) == 5 else []
        else:
            pts = 1; es = {}
            for l in exp.split("\n"):
                if l[:1] in LAB and l[1:2] in " 　": es[l[0]] = l[2:].strip()
                elif es: es[list(es)[-1]] += "\n" + l
            st = {l[0]: l[1:].strip() for l in text.split("\n") if re.match(r"^[アイウエオ]　", l)} if max(ans) <= 2 and len(opts) in (0, 2) else {}
            if st:
                opts = ["正しい", "誤り"]
                text = "\n".join(l for l in text.split("\n") if not (l[0] in LAB and l[1:].strip() == st.get(l[0])))
                if len(st) != 5: warn.append(f"{k} {q}: 記述 {list(st)}")
            elif len(opts) != 10: warn.append(f"{k} {q}: 選択肢 {len(opts)}")
            for l, a in zip(LAB, ans):
                it = {"label": l, "answer": a, "topic": topic, "exp": es.get(l, "")}
                if st: it["text"] = l + "　" + st.get(l, "")
                items.append(it)
            chk = [plain(st[l]) + str(a) if st else plain(opts[a - 1]) for l, a in zip(LAB, ans) if st.get(l) or a <= len(opts)]
        if "V" in s:
            for it in items: it["verify"] = True
        if ref and "E" not in s and ref["chk"] != chk: warn.append(f"{k} {q}: 使い回し元と正答の中身が違う\n    {chk}\n    {ref['chk']}")
        part = {"no": 1, "points": pts, "intro": "", "text": text, "options": opts, "items": items}
        qo["parts"] = [part]; ex["questions"].append(qo)
        done.setdefault(k, {})[q] = {"E": exp, "topic": topic, "theme": theme, "chk": chk}
        check(k, q, qo, warn)
        if not theme: warn.append(f"{k} {q}: テーマなし")
        if topic not in TOPICS: warn.append(f"{k} {q}: 分野 {topic}")
    return ex

def check(k, q, qo, warn):
    p = qo["parts"][0]; w = lambda t: warn.append(f"{k} {q}: {t}")
    for it in p["items"]:
        if len(it["exp"]) < 15: w(f"解説が短い {it['label']}")
        if not 1 <= it["answer"] <= len(p["options"]): w("正答が選択肢の範囲外")
    allt = [p["text"], *p["options"], *[i["exp"] for i in p["items"]], *[i.get("text", "") for i in p["items"]]]
    for t in allt:
        if "\ufffd" in t or "�" in t: w("文字化け")
        if re.sub(r"□□□　", "", t).count("□"): w("□が残っている: " + t[:60])
        t2 = re.sub(r"[^_^c√ov]<", "", t)
        op = len(re.findall(r"(?:_|\^|frac|√|ov)<", t))
        if op and t.count(">") < op: w("記法の閉じ忘れ: " + t[:80])
        if t in (p["text"], *p["options"]) and re.search(r"√(?!<)", t): w("根号の範囲なし: " + t[:80])
        if re.search(r"_<[^>]*$|\^<[^>]*$|>[_^]<\)", t): w("添字が不自然: " + t[-60:])
    if q[0] == "B" and "text" not in p["items"][0]:
        miss = [l for l in LAB if "{%s}" % l not in p["text"]]
        if miss: w(f"空欄が見つからない {miss}")
    if q[0] == "A" and all("｜" in o for o in p["options"]):
        n = {o.count("｜") + 1 for o in p["options"]} or {0}; have = len(set(re.findall(r"\{([A-E])\}", p["text"])))
        if len(n) > 1 or have != max(n): w(f"組合せの列数 {n} と空欄 {have} が合わない")

if __name__ == "__main__":
    W = Path(sys.argv[1]); only = sys.argv[2] if len(sys.argv) > 2 else None
    man = json.loads((R / "data/exams.json").read_text()); done, warn, themes = {}, [], {}
    size = json.loads((Path(__file__).parent / "sizes.json").read_text())
    for e in man["exams"]:
        k = e["id"]
        if not (R / "src" / f"{k}.txt").exists(): continue
        w = []; ex = build(k, W, done, w)
        ex = {"id": k, "label": e["label"], "date": e["date"], "subject": "無線工学A", "durationMin": 150, "maxScore": 125, "passScore": 75,
              "source": "第一級陸上無線技術士国家試験 無線工学A 問題・正答（公益財団法人日本無線協会）", "questions": ex["questions"]}
        ex["figs"] = {f: v for f, v in size.items() if f.startswith(f"img/{k}-a") or f.startswith(f"img/{k}-b")}   # 図の大きさ（表示枠の確保に使う）
        (R / f"data/{k}.json").write_text(json.dumps(ex, ensure_ascii=False, separators=(",", ":")))
        for q in ex["questions"]: themes.setdefault(done[k][q["name"].replace("-", "")]["theme"], [done[k][q["name"].replace("-", "")]["topic"], []])[1].append(f"{k}:{q['no']}-1")
        if not only or k == only: warn += w
    old = json.loads((R / "data/themes.json").read_text()) if (R / "data/themes.json").exists() else {"themes": []}
    ids = {t["name"]: t["id"] for t in old["themes"]}; n = max([int(i[1:]) for i in ids.values()] or [0])
    tl, parts = [], {}
    for name, (tp, ks) in themes.items():
        if name not in ids: n += 1; ids[name] = f"t{n}"
        tl.append({"id": ids[name], "name": name, "topic": tp})
        for x in ks: parts[x] = ids[name]
    (R / "data/themes.json").write_text(json.dumps({"themes": tl, "parts": parts}, ensure_ascii=False, indent=0))
    print("\n".join(warn) or "検査OK"); print({k: len(v) for k, v in done.items()}, "テーマ", len(tl))
