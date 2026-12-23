/* 使い方: リポジトリ直下で python3 -m http.server 8765 を動かしてから  node rikugi-a/tools/test/learner.test.js [伏せる回] [same,near の正答率]
   「伏せた回より前の全問を解く → 間違い直しを0問になるまで → 伏せた回を本番モードで受ける」を画面のボタン操作で通す。
   解く人は tools/simulate.py と同じ仮定（同じ問題・類題・初見で正答率が違う）の架空の人。 */
const { chromium } = require("playwright"); const { execFileSync } = require("child_process"); const path = require("path");
const T = process.argv[2] || "2026-07", [PS, PN] = (process.argv[3] || "0.85,0.65").split(",").map(Number);
const py = `import sys,json;sys.path.insert(0,sys.argv[1]);import simulate as s;i,Q,f=s.setup();print(json.dumps([x[4] for x in s.classify(sys.argv[2],i,Q,f)]))`;
const kinds = JSON.parse(execFileSync("python3", ["-c", py, path.join(__dirname, ".."), T], { env: { ...process.env, PYTHONDONTWRITEBYTECODE: "1" } }));
(async () => {
  const b = await chromium.launch(); let bad = 0; const ok = (c, m) => { console.log((c ? "OK  " : "NG  ") + m); if (!c) bad++; };
  const run = async (seed) => {
    const p = await (await b.newContext({ viewport: { width: 390, height: 844 } })).newPage(), errs = [];
    p.on("pageerror", (e) => errs.push(String(e))); await p.route(/googleapis|gstatic/, (r) => r.abort());
    await p.goto("http://localhost:8765/rikugi-a/"); await p.waitForSelector(".xlist");
    const r = await p.evaluate(async ({ T, kinds, PS, PN, seed }) => {
      let x = seed * 7919 + 1; const rnd = () => ((x = (x * 48271) % 2147483647) / 2147483647);
      const $ = (q) => document.querySelector(q), click = (q) => { const e = $(q); if (!e || e.disabled) throw new Error("押せない: " + q); e.click(); };
      const cur = () => { const s = S.sessions[View.key]; return DB.items[s.ids[s.idx]]; };
      const pick = (I, right) => { let a = I.answer; if (!right) { const n = I.options.length; a = ((a - 1 + 1 + Math.floor(rnd() * (n - 1))) % n) + 1; } click(`.choice[data-n="${a}"]`); };
      const solve = (rate) => { for (let g = 0; g < 700; g++) { pick(cur(), rnd() < rate); click('[data-act="check"]'); if ($('.bottombar [data-act="next"]')) click('.bottombar [data-act="next"]'); else { click('[data-act="finish"]'); return; } } };
      const home = () => { if ($('[data-act="back"]')) click('[data-act="back"]'); else if ($('[data-act="home"]')) click('[data-act="home"]'); };
      const log = { study: 0, first: 0, rounds: [] }, ids = DB.manifest.exams.map((e) => e.id).filter((e) => e.slice(0, 7) < T.slice(0, 7)).reverse();
      for (const e of ids) { click(`[data-act="practice"][data-exam="${e}"]`); solve(0.4); home(); }
      log.study = Object.keys(S.stats).length; log.first = wrongIds().length;
      for (let i = 0; i < 12 && wrongIds().length; i++) { click('[data-act="rwrong"]'); solve(0.75); home(); log.rounds.push(wrongIds().length); }
      click(`[data-act="exam"][data-exam="${T}"]`);
      const n = S.sessions[View.key].ids.length; let want = 0;
      for (let i = 0; i < n; i++) {
        const I = cur(), g = 1 / I.options.length, k = kinds[i], pr = k === "same" ? PS + (1 - PS) * g : k === "near" ? PN + (1 - PN) * g : g, right = rnd() < pr;
        if (right) want += I.p.points; pick(I, right); if (i < n - 1) click('.bottombar [data-act="next"]');
      }
      click('.bottombar [data-act="nav"]'); click('[data-act="asksubmit"]'); click('[data-act="submit"]');
      log.score = +$(".scorebig .n").textContent; log.want = want; log.pass = !/合格ラインまで/.test($app.textContent); log.hist = S.history[T].length; return log;
    }, { T, kinds, PS, PN, seed });
    ok(!errs.length && r.score === r.want && r.pass === (r.score >= 75) && r.rounds.at(-1) === 0, `${seed}人目：${r.study}解答を学習（初回の間違い ${r.first} → 直し ${r.rounds.join("→")}）→ ${T} 本番 ${r.score}点 ${r.pass ? "合格" : "不合格"}`);
    if (errs.length) console.log(errs); return r.score;
  };
  const v = []; for (let i = 0; i < 3; i++) v.push(...await Promise.all([1, 2, 3, 4].map((j) => run(i * 4 + j))));
  console.log(`平均 ${(v.reduce((a, c) => a + c, 0) / v.length).toFixed(1)}点・合格 ${v.filter((x) => x >= 75).length}/${v.length}人`);
  await b.close(); process.exit(bad ? 1 : 0);
})();
