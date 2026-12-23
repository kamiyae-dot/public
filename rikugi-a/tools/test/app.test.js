/* 使い方: リポジトリ直下で python3 -m http.server 8765 を動かしてから  node rikugi-a/tools/test/app.test.js
   画面を実際に操作して、採点・再開・記録の読み書き・全問題の表示を確かめる */
const { chromium } = require("playwright"); const fs = require("fs"), path = require("path");
const U = "http://localhost:8765/rikugi-a/"; let bad = 0;
const ok = (c, m) => { console.log((c ? "OK  " : "NG  ") + m); if (!c) bad++; };
const asFile = (o) => ({ name: "backup.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(o)) });
(async () => {
  const b = await chromium.launch();
  const open = async (w = 390, h = 844) => {
    const c = await b.newContext({ viewport: { width: w, height: h }, acceptDownloads: true }), p = await c.newPage();
    p.errs = []; p.on("pageerror", (e) => p.errs.push(String(e))); p.on("response", (r) => { if (r.status() >= 400) p.errs.push(r.url()); });
    await p.route(/googleapis|gstatic/, (r) => r.abort()); await p.goto(U); await p.waitForSelector(".xlist"); return p;
  };
  const D = (id) => JSON.parse(fs.readFileSync(path.join(__dirname, "../../data", id + ".json")));

  // 本番モード：全問正解、または B-1 の2つだけ間違える
  const exam = async (wrongB) => {
    const p = await open(), d = D("2026-07");
    const its = d.questions.flatMap((q) => q.parts[0].items.map((i) => ({ i, n: q.parts[0].options.length })));
    await p.click('[data-act="exam"][data-exam="2026-07"]');
    for (let k = 0; k < its.length; k++) {
      let a = its[k].i.answer; if (wrongB && (k === 20 || k === 21)) a = (a % its[k].n) + 1;
      if (k % 2) await p.click(`.choice[data-n="${a}"]`); else await p.keyboard.press(a === 10 ? "0" : String(a));
      if (k < its.length - 1) await p.click('.bottombar [data-act="next"]');
      if (k === 22) { await p.click('[data-act="pause"]'); await p.reload(); await p.waitForSelector(".xlist"); await p.click('[data-act="resume"]'); } // 途中でやめて再開
    }
    await p.click('.bottombar [data-act="nav"]'); await p.click('[data-act="asksubmit"]'); await p.click('[data-act="submit"]');
    const n = await p.textContent(".scorebig .n"), t = (await p.textContent(".qbars")).replace(/\s/g, "");
    ok(n === (wrongB ? "123" : "125") && p.errs.length === 0, `本番モード ${wrongB ? "B-1で2つ間違い" : "全問正解"} → ${n}点`);
    if (wrongB) {
      ok(/B-13\/5/.test(t) && /A問題100\/100/.test(t), "問題別の内訳 B-1 3/5・A問題 100/100");
      await p.click('[data-act="back"]'); ok((await p.textContent('[data-act="rwrong"] b')) === "2", "間違えた問題 2件");
      const [dl] = await Promise.all([p.waitForEvent("download"), p.click('[data-act="export"]')]);
      const o = JSON.parse(fs.readFileSync(await dl.path())); ok(o.app === "rikugi-a-drill", "記録の書き出し " + dl.suggestedFilename());
      const p2 = await open(); await p2.setInputFiles("#importFile", asFile(o)); await p2.click('[data-act="doimport"]');
      ok((await p2.textContent('[data-act="rwrong"] b')) === "2", "別の端末で読み込み");
      const p3 = await open(); await p3.setInputFiles("#importFile", asFile({ ...o, app: "system-drill" })); await p3.waitForTimeout(300);
      ok(/読み込めませんでした/.test(await p3.textContent("#app")) && !(await p3.$('[data-act="doimport"]')), "ほかのドリルの記録は断る");
    }
  };

  // 全350問を表示して、記法の残り・図の読み込み・横はみ出し・選択肢の数を見る
  const sweep = async (w) => {
    const p = await open(w);
    const res = await p.evaluate(async () => {
      const out = []; let n = 0; const figs = new Set(), re = /.{0,12}(frac<|[_^√]<|\[\[|undefined|NaN|｜).{0,12}/;
      for (const id of DB.order) {
        const I = DB.items[id], key = "practice:" + I.examId;
        S.sessions = {}; const s = newSession(key, "practice", "t", [id], { examId: I.examId }); s.answers[id] = I.answer; s.checked[id] = 1;
        openRunner(key); n++;
        const m = $app.textContent.match(re); if (m) out.push([id, "記法", m[0]]);
        if (document.documentElement.scrollWidth > innerWidth) out.push([id, "横はみ出し", document.documentElement.scrollWidth]);
        const c = document.querySelectorAll(".choice").length; if (c !== I.options.length) out.push([id, "選択肢", c]);
        document.querySelectorAll(".choice .txt, .choice .txt > span").forEach((e) => { if (e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).display !== "inline") out.push([id, "選択肢はみ出し", e.textContent.slice(0, 40)]); });
        if (document.querySelectorAll(".choice.right.sel").length !== 1) out.push([id, "正答表示"]);
        if (I.p.items.length > 1 && !document.querySelector(".blank.cur, .curstmt")) out.push([id, "現在の空欄なし"]);
        document.querySelectorAll("figure img").forEach((x) => figs.add(x.getAttribute("src"))); figs.add(I.q.src);
      }
      const r = await Promise.all([...figs].map((f) => new Promise((k) => { const i = new Image(); i.onload = () => k(null); i.onerror = () => k(f); i.src = f; })));
      r.filter(Boolean).forEach((f) => out.push([f, "図なし"]));
      return { out, n, figs: figs.size };
    });
    ok(!res.out.length && !p.errs.length, `幅${w}：全${res.n}解答・画像${res.figs}枚を表示`);
    if (res.out.length || p.errs.length) console.log(res.out.length, res.out.slice(0, 25), p.errs);
  };

  const N = JSON.parse(fs.readFileSync(path.join(__dirname, "../../data/notes.json")));
  const notes = async (w) => {
    const p = await open(w); await p.click('[data-act="notes"]');
    const r = await p.evaluate(() => { document.querySelectorAll("details.note").forEach((d) => (d.open = true)); const D = document.documentElement;
      return { n: document.querySelectorAll("details.note").length, li: document.querySelectorAll(".pts li").length, tr: document.querySelectorAll(".trap").length, over: D.scrollWidth - D.clientWidth, cut: [...document.querySelectorAll(".pts li,.trap span")].filter((e) => e.getBoundingClientRect().right > innerWidth - 8).length, bad: ($app.textContent.match(/.{0,9}(frac<|[_^√]<|undefined|NaN).{0,9}/) || [])[0], small: [...document.querySelectorAll(".notes-list *")].filter((e) => !/^(SUB|SUP)$/.test(e.tagName) && parseFloat(getComputedStyle(e).fontSize) < 12).length }; });
    const T = Object.values(N.themes), sum = (k) => T.reduce((a, c) => a + c[k].length, 0);
    ok(r.n === T.length && r.li === sum("points") && r.tr === sum("traps") && r.over <= 0 && !r.cut && !r.bad && !r.small && !p.errs.length, `幅${w}：要点カード${r.n}枚を表示 ` + (r.over > 0 || r.cut || r.bad || r.small || p.errs.length ? JSON.stringify([r, p.errs]) : ""));
    if (w !== 390) return p.context().close();
    await p.click('[data-act="rtheme"]'); const t = await p.evaluate(() => { const s = S.sessions[View.key], I = DB.items[s.ids[0]]; return [I.theme, I.answer, I.options.length]; });
    ok(t[0] === N.order[0], "カードからテーマの問題へ");
    await p.evaluate(() => { const s = S.sessions[View.key], id = s.ids[0], I = DB.items[id]; s.answers[id] = I.answer % I.options.length + 1; s.checked[id] = 1; render(); });
    ok(!!(await p.$("details.note[open]")), "間違えると要点が開く");
    await p.evaluate(() => { const s = S.sessions[View.key], id = s.ids[0]; s.answers[id] = DB.items[id].answer; render(); });
    ok(!!(await p.$("details.note:not([open])")), "正解なら閉じたまま"); await p.click('[data-act="pause"]'); ok(!!(await p.$(".notes-list")), "中断で要点カードへ戻る");
  };
  const misc = async () => {
    const p = await open();
    await p.click('[data-act="quick"][data-n="5"]'); ok((await p.$$(".choice")).length >= 2, "すきま学習が始まる");
    await p.click('[data-act="src"]'); ok(!!(await p.$(".srcfig img")), "原本を見る");
    const iw = () => p.evaluate(() => document.querySelector(".srcfig img").clientWidth), w1 = await iw(); await p.click(".srcfig"); const w2 = await iw(); await p.focus(".srcfig"); await p.keyboard.press("Enter");
    ok(w1 > 900 && w2 < 390 && (await iw()) === w1, `原本はスマホで読める大きさで開き、タップで全体表示（${w1}→${w2}px）`); await p.click('[data-act="pause"]');
    await p.click('[data-act="themes"]'); ok((await p.$$(".trow")).length === 97, "テーマ97件");
    ok((await p.$$('[data-act="tnote"]')).length === N.order.length, "テーマ一覧の要点ボタン"); await p.click('[data-act="tnote"]'); ok(!!(await p.$(".tnote details[open]")), "一覧で要点を開く"); await p.click('[data-act="home"]');
    await p.click('[data-act="forecast"]'); await p.click('[data-kind="top"]'); ok(/\/ 45/.test(await p.textContent(".runbar")), "予想 上位25問＝45解答"); await p.click('[data-act="pause"]');
    await p.click('[data-kind="slot:mea"]'); ok(/予想問題：測定/.test(await p.textContent(".runbar")) && !p.errs.length, "分野ごとの予想");
    const e = await (await b.newContext()).newPage(); await e.clock.setFixedTime(new Date("2027-01-21T00:00:01+09:00"));
    await e.route(/googleapis|gstatic/, (r) => r.abort()); await e.goto(U); await e.waitForTimeout(400); ok(/公開は終了/.test(await e.textContent("#app")), "公開期限後は表示しない");
  };

  await Promise.all([exam(false), exam(true), sweep(360), sweep(1100), misc(), notes(320), notes(390), notes(1100)]);
  await b.close(); console.log(bad ? `失敗 ${bad}件` : "すべてOK"); process.exit(bad ? 1 : 0);
})();
