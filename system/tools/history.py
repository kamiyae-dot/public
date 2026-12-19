"""電気通信システムドリル：収録外の古い回（H27-1〜R3-1）と収録10回の「同じ問題」を突き合わせ、data/history.json に書き出す。

使い方: python3 system/tools/history.py
  ・古い回の問題・正答PDFを tools/.cache/ に取得する（2回目以降はキャッシュを使う）。
    出典：一般財団法人日本データ通信協会（電気通信国家試験センター）「電気通信主任技術者試験 問題・正答」。
    取得元は、公式PDFを回ごとに掲載している 電気通信主任技術者 過去問解説.com（https://denkitsushin.com/blog-entry-25.html）。
  ・pdftotext（poppler-utils）が必要。H24〜H26 は画像のPDFで文字が取れないため対象外。
  ・同じ問題の判定：同じ問題番号で、問題文の一致率 0.85 以上。図のある問題は選択肢も一致すること
    （同じ問題文で図だけ違う問題を区別するため）。言い回しを変えた再出題（問題文 0.6 以上・選択肢の8割以上と正答が一致）も同じとみなす。収録10回どうしは themes.json の similar（図も比較済み）を使う。

■ 分かったこと（22回分）：R3-2 以降は毎回 20問中 14〜18問が過去問の再出題。同じ問題番号で出る。
"""
import json, re, difflib, unicodedata, subprocess, pathlib, urllib.request, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "tools" / ".cache"
URL = "https://www.denkitsushin.com/past_test_document/system/{}_system{}.pdf"
OLD = [("27_1", "h27-1", "平成27年度 第1回"), ("27_2", "h27-2", "平成27年度 第2回"), ("28_1", "h28-1", "平成28年度 第1回"),
       ("28_2", "h28-2", "平成28年度 第2回"), ("29_1", "h29-1", "平成29年度 第1回"), ("29_2", "h29-2", "平成29年度 第2回"),
       ("30_1", "h30-1", "平成30年度 第1回"), ("30_2", "h30-2", "平成30年度 第2回"), ("31_1", "h31-1", "平成31年度 第1回"),
       ("r1_2", "r01-2", "令和元年度 第2回"), ("r2_2", "r02-2", "令和2年度 第2回"), ("r3_1", "r03-1", "令和3年度 第1回")]
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))


def fetch(src):
    CACHE.mkdir(parents=True, exist_ok=True)
    out = {}
    for suf in ("", "_ans"):
        pdf = CACHE / f"{src}_system{suf}.pdf"
        if not pdf.exists():
            req = urllib.request.Request(URL.format(src, suf), headers={"User-Agent": "Mozilla/5.0"})
            pdf.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        txt = pdf.with_suffix(".txt")
        if not txt.exists():
            subprocess.run(["pdftotext", "-layout", str(pdf), str(txt)], check=True, stderr=subprocess.DEVNULL)
        out[suf or "q"] = txt.read_text(encoding="utf-8", errors="ignore")
    return out


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"\[\[img:[^\]]*\]\]", "", s); s = re.sub(r"\{.\}", "", s); s = re.sub(r"\(小計.*", "", s)
    return re.sub(r"[\s〔〕\[\]]", "", s)


def parse(t, a):
    m = re.search(r"次ページ\s*以降", t); t = t[m.start():]
    j = t.find("試験問題についての特記事項"); t = t[:j] if j > 0 else t
    qs = {}
    parts = re.split(r"\n\s*問\s*([０-９0-9]{1,2})\s", t)
    for k in range(1, len(parts), 2):
        n = int(unicodedata.normalize("NFKC", parts[k]))
        if 1 <= n <= 20 and n not in qs: qs[n] = parts[k + 1]
    ans = {int(unicodedata.normalize("NFKC", m.group(1))): int(m.group(2)) for m in re.finditer(r"問\s*([０-９0-9]{1,2})\s+([1-5])\b", a)}
    assert len(qs) == 20 and len(ans) == 20, (len(qs), len(ans))
    return qs, ans


def main():
    man = load("data/exams.json"); TH = load("data/themes.json")
    drill = [e["id"] for e in reversed(man["exams"]) if e.get("file")]
    IT = {}
    for src, eid, _ in OLD:
        tx = fetch(src); qs, ans = parse(tx["q"], tx["_ans"])
        for n, t in qs.items():
            f = norm(t)
            IT[f"{eid}:{n}-1"] = dict(e=eid, s=n, stem=f.split("①")[0], full=f, opt=f[f.find("①"):] if "①" in f else "", ans=ans[n], old=True)
    for e in drill:
        for q in load(f"data/{e}.json")["questions"]:
            p = q["parts"][0]
            IT[f"{e}:{q['no']}-1"] = dict(e=e, s=q["no"], stem=norm(p["text"]), opts=[norm(o) for o in p["options"]], ans=p["items"][0]["answer"], old=False)
    r = lambda a, b: difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()

    def same(a, b):
        A, B = IT[a], IT[b]
        L = min(len(A["stem"]), len(B["stem"])) + 10
        x = r(A["stem"][:L], B["stem"][:L])
        # 言い回しを変えた再出題：問題文がある程度似ていて、選択肢がそろって一致し、正答も同じ
        if x >= 0.6 and not (A["old"] and B["old"]):
            d, o = (A, B) if not A["old"] else (B, A)
            if d.get("ans") == o["ans"] and sum(1 for z in d["opts"] if z in o["full"]) / len(d["opts"]) >= 0.8: return True
        if x < 0.85: return False
        if "図" not in A["stem"] and "図" not in B["stem"]: return True
        if A["old"] and B["old"]: return r(A["opt"][:120], B["opt"][:120]) >= 0.7
        d, o = (A, B) if not A["old"] else (B, A)
        return sum(1 for z in d["opts"] if len(z) < 2 or z in o["full"]) / len(d["opts"]) >= 0.6

    par = {k: k for k in IT}
    def F(k):
        while par[k] != k: par[k] = par[par[k]]; k = par[k]
        return k
    for g in TH.get("similar", []):
        for k in g[1:]: par[F(k)] = F(g[0])
    keys = sorted(IT)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            A, B = IT[a], IT[b]
            if A["e"] == B["e"] or A["s"] != B["s"] or not (A["old"] or B["old"]): continue
            if same(a, b): par[F(a)] = F(b)
    groups = collections.defaultdict(list)
    for k in IT: groups[F(k)].append(k)
    seq = [eid for _, eid, _ in OLD] + drill
    pos = {e: i for i, e in enumerate(seq)}
    fams = sorted((sorted(g, key=lambda k: (pos[IT[k]["e"]], k)) for g in groups.values() if any(IT[k]["old"] for k in g)),
                  key=lambda g: (IT[g[0]]["s"], pos[IT[g[0]]["e"]]))
    out = {"schema": 1, "source": "一般財団法人日本データ通信協会「電気通信主任技術者試験 問題・正答」",
           "exams": [{"id": eid, "label": lab} for _, eid, lab in OLD],
           "answers": {k: IT[k]["ans"] for k in sorted(IT) if IT[k]["old"]},
           "families": fams}
    (ROOT / "data/history.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    per = collections.Counter()
    for g in groups.values():
        for k in g:
            if any(pos[IT[o]["e"]] < pos[IT[k]["e"]] for o in g): per[IT[k]["e"]] += 1
    print("過去問の再出題（20問中）:", " ".join(f"{e}:{per[e]}" for e in seq))
    print(f"wrote data/history.json（古い回 {len(OLD)}回・グループ {len(fams)}）")


if __name__ == "__main__":
    main()
