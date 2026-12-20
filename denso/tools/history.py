"""伝送交換設備ドリル：収録外の古い回（H27-1〜R3-1）と収録10回の「同じ問題」を突き合わせ、data/history.json に書き出す。

使い方: python3 denso/tools/history.py
  ・古い回の問題・正答PDFを tools/.cache/ に取得する（2回目以降はキャッシュを使う。git 管理外）。
    出典：一般財団法人日本データ通信協会（電気通信国家試験センター）「電気通信主任技術者試験 問題・正答」。
    取得元は、公式PDFを回ごとに掲載している 電気通信主任技術者 過去問解説.com（https://denkitsushin.com/）。
  ・pdftotext（poppler-utils）が必要。
  ・H27-1〜R2-2 は旧形式（5問×8解答＝40解答）、R3-1 以降は現行形式（9問・60解答）。問題番号の位置は形式で違うので、
    同じ問題かどうかは内容（文章の一致率）だけで判定する。
  ・単位：小問（(1)(2)…）。旧形式で (ⅰ)(ⅱ)… に分かれた小問は、その1つずつを単位にする（現行形式の小問1つに当たる）。
  ・同じ問題：本文＋解答群を正規化（NFKC・空白と空欄記号と丸数字を除く）した文の一致率が 0.8 以上、
    または 本文（解答群より前）の一致率が 0.85 以上で、文章の選択肢の半分以上が同じ文（一致率 0.85 以上）＝選択肢を一部入れ替えた再出題。
    連鎖はまとめる。
  ・古い回の小問のテーマ（unitTheme）：同じ問題グループに収録回の小問があればそのテーマ。無ければ、
    文字2〜3文字の並びの TF-IDF で最も近い収録回の小問のテーマ（収録10回で1回分を伏せて試すと正解82%）。
    forecast.py が「そのテーマが何回出ていないか」を数えるのに使う。
"""
import json, re, math, difflib, collections, unicodedata, subprocess, pathlib, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "tools" / ".cache"
URL = "https://www.denkitsushin.com/past_test_document/setubi/{}"
OLD = [("27_1", "h27-1", "平成27年度 第1回"), ("27_2", "h27-2", "平成27年度 第2回"), ("28_1", "h28-1", "平成28年度 第1回"),
       ("28_2", "h28-2", "平成28年度 第2回"), ("29_1", "h29-1", "平成29年度 第1回"), ("29_2", "h29-2", "平成29年度 第2回"),
       ("30_1", "h30-1", "平成30年度 第1回"), ("30_2", "h30-2", "平成30年度 第2回"), ("31_1", "h31-1", "平成31年度 第1回"),
       ("r1_2", "r01-2", "令和元年度 第2回"), ("r2_2", "r02-2", "令和2年度 第2回"), ("r3_1", "r03-1", "令和3年度 第1回")]
LABELS = "アイウエオカキクケコ"
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
nk = lambda s: unicodedata.normalize("NFKC", s)


def fetch(src):
    CACHE.mkdir(parents=True, exist_ok=True)
    out = []
    for suf in ("", "_ans"):
        pdf = CACHE / f"{src}_setubi{suf}.pdf"
        if not pdf.exists():
            req = urllib.request.Request(URL.format(pdf.name), headers={"User-Agent": "Mozilla/5.0"})
            pdf.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        txt = pdf.with_suffix(".txt")
        if not txt.exists():
            subprocess.run(["pdftotext", "-layout", str(pdf), str(txt)], check=True, stderr=subprocess.DEVNULL)
        out.append(txt.read_text(encoding="utf-8", errors="ignore"))
    return out


def parse(t, a):
    """問題PDFのテキストを単位に分け、正答と組み合わせる。戻り値 {"Q-P" or "Q-P-s": {"labels": [...], "answers": [...], "text": raw}}"""
    t = t[re.search(r"次ページ\s*以降", t).end():]
    j = t.find("試験問題についての特記事項"); t = t[:j] if j > 0 else t
    t = re.sub(r"\n\s*[0-9０-９]{1,2}\s*\n", "\n", t)  # ページ番号
    ans = {}
    for line in a.splitlines():  # 旧形式の正答PDFは伝送交換→線路の順。先に出る伝送交換の行を使う
        m = re.search(r"問\s*([0-9０-９])\s+((?:[0-9０-９]{1,2}|-)(?:\s+(?:[0-9０-９]{1,2}|-))+)\s*$", line)
        if m: ans.setdefault(int(nk(m.group(1))), [int(nk(x)) for x in m.group(2).split() if x != "-"])
    units = {}
    qs = re.split(r"\n\s*問\s*([0-9０-９])\s+次\s*の\s*問\s*い", t)
    for k in range(1, len(qs), 2):
        qn = int(nk(qs[k])); body = qs[k + 1]; qlabels = []
        ps = re.split(r"\n\s*\(\s*([0-9０-９])\s*\)\s", body)
        for i in range(1, len(ps), 2):
            pn = int(nk(ps[i])); txt = ps[i + 1]
            subs = re.split(r"\n\s*\(\s*[ⅰⅱⅲⅳⅴ]\s*\)\s", txt)
            chunks = [(f"{qn}-{pn}", txt)] if len(subs) == 1 else [(f"{qn}-{pn}-{s}", subs[s]) for s in range(1, len(subs))]
            for key, c in chunks:
                labels = []
                for L in re.findall(r"\(\s*([ア-コ])\s*\)", c):
                    if L not in labels and L not in qlabels: labels.append(L)
                qlabels += labels
                units[key] = {"labels": labels, "text": c}
        a_q = ans.get(qn, [])
        assert len(a_q) == len(qlabels), (qn, len(a_q), qlabels)
        amap = dict(zip(qlabels, a_q))
        for key, u in units.items():
            if key.split("-")[0] == str(qn): u["answers"] = [amap[L] for L in u["labels"]]
    return units


def norm(s):
    s = nk(s)
    s = re.sub(r"\[\[img:[^\]]*\]\]|\{.\}|\(\s*[ア-コ]\s*\)|<\([^>]*\)の解答群>|\(小計[^)]*\)|\(\d+点[^)]*\)", "", s)
    s = re.sub(r"[①-⑳]", "", s)
    return re.sub(r"[\s〔〕\[\]<>()（）、。,.]", "", s)


def split_opts(raw):
    """古い回の単位の生テキストを（本文, 文章の選択肢の一覧）に分ける"""
    t = nk(raw); m = re.search(r"<\s*\(", t)
    if not m: return norm(t), []
    body, rest = t[:m.start()], t[m.start():]
    parts = re.split(r"[①-⑳]", rest)[1:]
    return norm(body), [norm(x) for x in parts]


def same_opts(a, b):
    a = [x for x in a if len(x) > 15]
    if not a or not b: return False
    hit = sum(1 for x in a if any(difflib.SequenceMatcher(None, x, y, autojunk=False).ratio() >= 0.85 for y in b))
    return hit / len(a) >= 0.5


def guess_themes(old_text, drill_text, thp, fams):
    """古い回の小問ごとにテーマを付ける（同じ問題グループの収録回の小問 → 無ければ最も近い収録回の小問）"""
    gram = lambda s: collections.Counter(s[i:i + n] for n in (2, 3) for i in range(len(s) - n + 1))
    clean = lambda s: re.sub(r"[\s\d、。，．（）()「」]", "", s)
    G = {k: gram(clean(v)) for k, v in {**drill_text, **old_text}.items()}
    df = collections.Counter(g for c in G.values() for g in c); N = len(G)
    def vec(c):
        v = {g: (1 + math.log(n)) * math.log(N / df[g]) for g, n in c.items()}; z = math.sqrt(sum(x * x for x in v.values())) or 1
        return {g: x / z for g, x in v.items()}
    V = {k: vec(c) for k, c in G.items()}
    fam_theme = {}
    for g in fams:
        ds = [k for k in g if k in thp]
        if ds:
            for k in g: fam_theme[k] = thp[ds[-1]]
    out = {}
    for k in old_text:
        if k in fam_theme: out[k] = fam_theme[k]; continue
        best = max(drill_text, key=lambda d: sum(x * V[d].get(g, 0) for g, x in V[k].items()))
        out[k] = thp[best]
    return out


def main():
    man = load("data/exams.json")
    drill = [e["id"] for e in reversed(man["exams"]) if e.get("file")]
    text, stem, opts, ttext = {}, {}, {}, {}
    exams = []
    for src, eid, label in OLD:
        t, a = fetch(src)
        us = parse(t, a)
        exams.append({"id": eid, "label": label, "src": src, "units": {k: {"labels": u["labels"], "answers": u["answers"]} for k, u in us.items()}})
        for k, u in us.items():
            text[f"{eid}:{k}"] = norm(u["text"]); stem[f"{eid}:{k}"], opts[f"{eid}:{k}"] = split_opts(u["text"])
    for eid in drill:
        d = load(f"data/{eid}.json")
        for q in d["questions"]:
            for p in q["parts"]:
                o = p.get("options") if isinstance(p.get("options"), list) else []
                k = f"{eid}:{q['no']}-{p['no']}"
                text[k] = norm(p.get("intro", "") + p.get("text", "") + "".join(o))
                stem[k] = norm(p.get("intro", "") + p.get("text", "")); opts[k] = [norm(x) for x in o]
                ttext[k] = text[k] + norm("".join(x for it in p["items"] for x in (it.get("options") or [])))
    keys = list(text); par = {k: k for k in keys}
    def F(k):
        while par[k] != k: par[k] = par[par[k]]; k = par[k]
        return k
    ex = lambda k: k.split(":")[0]
    for i, a in enumerate(keys):
        for b in keys[:i]:
            if ex(a) == ex(b) or len(text[a]) < 30 or len(text[b]) < 30: continue
            sm = difflib.SequenceMatcher(None, text[a], text[b], autojunk=False)
            if sm.real_quick_ratio() >= 0.8 and sm.quick_ratio() >= 0.8 and sm.ratio() >= 0.8: par[F(a)] = F(b); continue
            ss = difflib.SequenceMatcher(None, stem[a], stem[b], autojunk=False)
            if len(stem[a]) >= 20 and ss.quick_ratio() >= 0.85 and ss.ratio() >= 0.85 and same_opts(opts[a], opts[b]): par[F(a)] = F(b)
    groups = {}
    for k in keys: groups.setdefault(F(k), []).append(k)
    order = {e: i for i, e in enumerate([o[1] for o in OLD] + drill)}
    fams = sorted([sorted(g, key=lambda k: (order[ex(k)], k)) for g in groups.values() if len(g) > 1], key=lambda g: g[0])
    old_keys = [k for k in text if k not in ttext]
    ut = guess_themes({k: text[k] for k in old_keys}, ttext, load("data/themes.json")["parts"], fams)
    (ROOT / "data/history.json").write_text(json.dumps({"schema": 1, "exams": exams, "families": fams, "unitTheme": ut}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(exams)} old exams, {len(fams)} families covering {sum(map(len, fams))} units")


if __name__ == "__main__":
    main()
