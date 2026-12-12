# 線路設備ドリル 頻出テーマ別演習 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 線路設備ドリルに、過去10回の出題傾向から次回出やすいテーマを優先して学べる「頻出テーマで学ぶ」ページを追加する。

**Architecture:** テーマ対応表 `senro/data/themes.json` を新設し、`senro/index.html` が起動時に読み込む。出やすさは純粋関数 `themeStats()` で算出し、ホームの入口カードと専用ビュー `View.name === "themes"` で表示する。演習は既存の `startReview` / runner をそのまま使う。

**Tech Stack:** 素の HTML/CSS/JS（1ファイル）、JSON、検証は Python（データ）と Playwright（画面）。

**Spec:** `docs/superpowers/specs/2026-12-12-senro-theme-drill-design.md`

## Global Constraints
- 変更は `senro/` のみ。他ドリル・既存の回別 JSON・localStorage のキー `senro-drill-v1` と既存データ形式は変えない。
- 出やすさの表示には必ず根拠「出題 n/10回・前回 ◯◯」を併記する。
- テーマ数は 60〜80 程度。全小問（約310）にちょうど1テーマ。
- 見た目は既存の CSS 変数（--omr, --ok, --line 等）とコンポーネント（.panel, .btn, .bar, .section-head）に合わせ、ライト/ダーク両対応、幅 360px で崩れない。
- `themes.json` が読めない場合も既存機能は通常どおり動く（入口カードを出さないだけ）。

## Review Focus
- themes.json の読み込み失敗 → ホームは従来どおり表示、エラーにならない。（Task 2 で検証）
- 小問の取りこぼし・二重割当て → 検証スクリプトで 0 件。（Task 1）
- 一度も解いていない状態 → 正答率は「未着手」表示、0% と出さない。（Task 3）
- 学習途中でテーマを再度「解く」 → 既存同様、続きから一覧に出て再開できる。（Task 3）
- スマホ幅 360px・ダークモード → 出題ストリップがはみ出さない。（Task 3 スクリーンショット）

---

### Task 1: テーマ対応表データ

**Files:**
- Create: `senro/data/themes.json`
- Create: `senro/THEMES.md`（テーマごとの所属小問一覧、確認用）
- Create (scratch): `$SCRATCH/check_themes.py`

**Interfaces:**
- Produces: `themes.json` = `{ "schema": 1, "themes": [{ "id": str, "name": str, "topic": <exams.json の topic id> }], "parts": { "<回id>:<大問>-<小問>": "<theme id>" } }`。

- [ ] Step 1: `check_themes.py` を書く：全回の全小問キーが `parts` にちょうど1つあること、参照 theme id が全て定義済み、未使用テーマ 0、テーマ数 60〜80、topic id が exams.json に存在。
- [ ] Step 2: 実行して FAIL（ファイルなし）を確認。
- [ ] Step 3: 設問 intro・本文を読み、テーマを定義して全小問に割り当てる。名前は受験者が見て分かる短い日本語（例「修理系装置の信頼性計算」「一様線路の一次・二次定数」「管路・電柱の張力計算（図問題）」）。
- [ ] Step 4: 実行して PASS。`THEMES.md` を生成（テーマ名・出題回・各小問の intro 冒頭）。
- [ ] Step 5: Commit。

### Task 2: 読み込みと出やすさの算出

**Files:** Modify: `senro/index.html`（data 部・stats helpers 部）

**Interfaces:**
- Consumes: Task 1 の themes.json。
- Produces: `DB.themes`（配列）、`DB.partTheme`（key→id）、`DB.items[id].theme`、`themeStats(): Array<{ id, name, topic, ids: string[], hits: boolean[10] /*古い回→新しい回*/, count, lastLabel, gap, tier: "every"|"due"|"often"|"some"|"rare", n, c, seen, wrong }>`（出やすい順に整列済み）。

出やすさ（tier）の規則（回の並び：最古=0 … 最新=9、次回=10、gap = 10 − 最後に出た位置）：
- every（◎ほぼ毎回）：count ≥ 7
- due（△ご無沙汰・狙い目）：count ≥ 2 かつ gap ≥ round(10 / count)
- often（○よく出る）：count ≥ 4
- some（・ときどき）：count 2〜3
- rare（まれ）：count = 1
並び：tier 順（every, due, often, some, rare）→ count 降順 → 最後に出た位置が新しい順。

- [ ] Step 1: Playwright 確認スクリプト `$SCRATCH/check_ui.js` に、`themeStats()` を評価し「全テーマの ids 合計 = DB.order.length」「先頭の tier が every」「修理系装置の信頼性のテーマが every」を確かめるチェックを書く。themes.json を 404 にした場合にホームが表示されることも確かめる（route で遮断）。
- [ ] Step 2: 実行して FAIL。
- [ ] Step 3: `loadData()` で themes.json を `catch` 付きで読み込み、`indexExam` 後に items へ theme を付与。`themeStats()` を実装。
- [ ] Step 4: PASS。Commit。

### Task 3: 画面（入口カード・テーマページ・まとめて解く）

**Files:** Modify: `senro/index.html`（CSS、renderHome、render、新規 renderThemes、startReview、クリック処理）

**Interfaces:**
- Consumes: Task 2 の `themeStats()`。
- Produces: `View.name = "themes"`、`View.tfilter: "all"|"todo"|"weak"`、`startReview("theme", id)`（キー `review:theme:<id>`）、`startReview("pack", kind)`（キー `review:pack:<kind>`、kind = "every" | "hit"）。

ページデザイン：
- ホーム：「試験回を選ぶ」の直後に入口カード（.exam 系の枠）。見出し「頻出テーマで学ぶ」、一行説明「過去10回の出題傾向から、次回出やすいテーマを優先して解く」、上位3テーマの名前と根拠、ボタン「テーマ一覧を開く」。
- テーマページ上部：戻るボタン、タイトル、試験日までの日数、出やすさの決め方を1〜2行で説明（「◎は10回中7回以上。△は平均の出題間隔より長く出ていないテーマ」等）、tier の凡例。
- 直前パック（強調枠 .resume と同系の配色）：「◎ほぼ毎回のテーマをまとめて解く（n解答）」と「◎＋△のうち未着手・正答率60%未満だけ解く（n解答）」の2ボタン。0件なら無効化。
- 絞り込みチップ（.filters を流用）：すべて／未着手あり／苦手（正答率60%未満）。
- テーマ行：左に tier バッジ（◎/△/○/・/空、色は ◎=--omr、△=--flag、他=--muted）、テーマ名、分野名（小さく）、根拠「出題 n/10回・前回 R7-2」。その下に **出題ストリップ**：10マスの横並び（古→新、出た回は塗り、マス下に年度略号は行の先頭テーマのみではなくページ上部に1回だけ見出しとして表示）＋右端に点線の「次回」マス。右に自分の正答率バー（未着手は「未着手」）と「解く」ボタン。
- tier ごとに小見出しで区切る（◎ほぼ毎回 → △ご無沙汰 → ○よく出る → ・ときどき → まれ）。

- [ ] Step 1: check_ui.js に追加：ホームに入口カードがある／テーマページを開くと行数 = テーマ数／ストリップのマス数が 10＋次回／「解く」で runner に入り出題数 = そのテーマの解答数で先頭が最新回／未着手テーマは「未着手」表示／中断して戻ると「続きから」に出る／幅 360px で横スクロールなし（`document.documentElement.scrollWidth <= 360`）／ダークでスクリーンショット。
- [ ] Step 2: FAIL を確認。
- [ ] Step 3: 実装。
- [ ] Step 4: PASS。スクリーンショット（ライト・ダーク・360px）を目視確認。
- [ ] Step 5: README の線路設備の説明に1行追記。Commit・push。
