"""法規ドリル：収録外の古い回（H27-1〜R3-1）と収録10回の「同じ問題」を突き合わせ、data/history.json に書き出す。

使い方: python3 tools/history.py
  ・古い回の問題・正答PDFを tools/.cache/ に取得する（2回目以降はキャッシュを使う。git 管理外）。
    出典：一般財団法人日本データ通信協会（電気通信国家試験センター）「電気通信主任技術者試験 問題・正答」。
    取得元は、公式PDFを回ごとに掲載している 電気通信主任技術者 過去問解説.com（https://denkitsushin.com/）。
  ・pdftotext（poppler-utils）が必要。
  ・単位：小問（問n の (1)(2)…）。法規は古い回も「問1〜問5 × 小問5つ」で、位置（問・小問）をそのまま比べられる。
  ・同じ問題の判定は線路設備（senro/tools/history.py）と同じ：本文＋解答群を正規化した文の一致率 0.8 以上、
    または 本文の一致率 0.85 以上で文章の選択肢の半分以上が同じ文（選択肢を一部入れ替えた再出題）。連鎖はまとめる。
"""
import json, re, difflib, unicodedata, subprocess, pathlib, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "tools" / ".cache"
URL = "https://www.denkitsushin.com/past_test_document/houki/{}"
OLD = [("27_1", "h27-1", "平成27年度 第1回"), ("27_2", "h27-2", "平成27年度 第2回"), ("28_1", "h28-1", "平成28年度 第1回"),
       ("28_2", "h28-2", "平成28年度 第2回"), ("29_1", "h29-1", "平成29年度 第1回"), ("29_2", "h29-2", "平成29年度 第2回"),
       ("30_1", "h30-1", "平成30年度 第1回"), ("30_2", "h30-2", "平成30年度 第2回"), ("31_1", "h31-1", "平成31年度 第1回"),
       ("r1_2", "r01-2", "令和元年度 第2回"), ("r2_2", "r02-2", "令和2年度 第2回"), ("r3_1", "r03-1", "令和3年度 第1回")]
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
nk = lambda s: unicodedata.normalize("NFKC", s)


def fetch(src):
    CACHE.mkdir(parents=True, exist_ok=True)
    out = []
    for suf in ("", "_ans"):
        pdf = CACHE / f"{src}_houki{suf}.pdf"
        if not pdf.exists():
            req = urllib.request.Request(URL.format(pdf.name), headers={"User-Agent": "Mozilla/5.0"})
            pdf.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        txt = pdf.with_suffix(".txt")
        if not txt.exists():
            subprocess.run(["pdftotext", "-layout", str(pdf), str(txt)], check=True, stderr=subprocess.DEVNULL)
        out.append(txt.read_text(encoding="utf-8", errors="ignore"))
    return out


def parse(t, a):
    """問題PDFのテキストを小問に分け、正答と組み合わせる。戻り値 {"Q-P": {"labels": [...], "answers": [...], "text": raw}}"""
    t = t[re.search(r"次\s*ページ\s*以\s*降", t).end():]
    j = t.find("試験問題についての特記事項"); t = t[:j] if j > 0 else t
    t = re.sub(r"\n\s*[0-9０-９]{1,2}\s*\n", "\n", t)  # ページ番号
    ans = {}
    for line in a.splitlines():  # 正答PDFは伝送交換・線路の2段（同じ内容）。後の行で上書き
        m = re.search(r"問\s*([0-9０-９])\s+((?:[0-9０-９]{1,2}|-)(?:\s+(?:[0-9０-９]{1,2}|-))+)\s*$", line)
        if m: ans[int(nk(m.group(1)))] = [int(nk(x)) for x in m.group(2).split() if x != "-"]
    units = {}
    qs = re.split(r"\n\s*問\s*([1-5１-５])\s+次\s*の\s*各\s*問\s*い", t)
    assert len(qs) == 11, len(qs)
    for k in range(1, len(qs), 2):
        qn = int(nk(qs[k])); body = qs[k + 1]; qlabels = []
        ps = re.split(r"\n\s*\(\s*([1-9１-９])\s*\)\s", body)
        for i in range(1, len(ps), 2):
            pn = int(nk(ps[i])); txt = ps[i + 1]; labels = []
            for L in re.findall(r"\(\s*([ア-コ])\s*\)", txt):
                if L not in labels and L not in qlabels: labels.append(L)
            qlabels += labels
            units[f"{qn}-{pn}"] = {"labels": labels, "text": txt}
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
    return re.sub(r"[\s〔〕\[\]<>()（）、。,.｢｣「」]", "", s)


def split_opts(raw):
    """古い回の小問の生テキストを（本文, 文章の選択肢の一覧）に分ける"""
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


def main():
    man = load("data/exams.json")
    drill = [e["id"] for e in reversed(man["exams"]) if e.get("file")]
    text, stem, opts = {}, {}, {}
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
                o += [x for it in p["items"] for x in (it.get("options") if isinstance(it.get("options"), list) else [])]
                k = f"{eid}:{q['no']}-{p['no']}"
                body = p.get("intro", "") + p.get("text", "") + "".join(it.get("text", "") for it in p["items"])
                text[k] = norm(body + "".join(o)); stem[k] = norm(body); opts[k] = [norm(x) for x in o]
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
    fams = sorted([sorted(g, key=lambda k: (order[ex(k)], k)) for g in groups.values() if len(g) > 1], key=lambda g: (order[ex(g[0])], g[0]))
    (ROOT / "data/history.json").write_text(json.dumps({"schema": 1, "exams": exams, "families": fams}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(exams)} old exams, {sum(len(e['units']) for e in exams)} old units, {len(fams)} families covering {sum(map(len, fams))} units")


if __name__ == "__main__":
    main()
