# 線路設備 テーマの要点カード Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 応用力が要る上位40テーマに要点カードを付け、解答後・頻出テーマページ・今日の学習「テーマで固める」から使えるようにする。

**Architecture:** `tools/notes_src.py` がテーマの優先順位と材料（公式の正しい記述）を出し、カードは `data/notes.json` に手で書く。`check_notes.py` が根拠と裏づけを検査する。`index.html` が notes.json を読み、表示する。

**Tech Stack:** 単一HTML（素のJS）、Python 3 ツール、Playwright による確認。

**Spec:** docs/superpowers/specs/2026-12-19-senro-theme-notes-design.md

## Global Constraints
- 要点 5〜8行・1行60字以内、ひっかけ 0〜4行、各行に根拠キー（収録回の小問キー `rNN-N:q-p`）1つ以上。根拠の小問はそのテーマのもの。
- 行の数値・英字用語は根拠材料に現れること。そうでない補足行は `note: true`。
- notes.json が無い・テーマにカードが無い場合は何も表示しない。保存データ（`senro-drill-v1`）の形は変えない。
- カード末尾に「要点は過去問の正しい記述をもとにまとめたものです」。
- PDF・作業用の材料ファイルはコミットしない。

## Review Focus
- notes.json が無い/壊れている → ドリルは今まで通り動く（Task 3 のテストで notes を消して確認）。
- カードの無いテーマの問題 → 解答後に何も出ない（Task 3）。
- 全テーマ習熟済み → 「テーマで固める」が空表示で落ちない（Task 4）。
- テーマ学習を中断 → ホームに戻り「続き」で再開（Task 4）。
- 360px ダーク → 横スクロールなし（Task 3・4）。

---

### Task 1: 優先順位と材料の書き出し（notes_src.py）
**Files:** Create `senro/tools/notes_src.py`. Test: scratch `check_notes_src.py`.
**Produces:** `python3 tools/notes_src.py` → stdout に順位表、`tools/.cache/notes_src/<theme>.txt`（各小問キーごとに完成文・正しい文・誤り選択肢と正答）、`rank()` = テーマIDの配列（配点×初出割合の降順）。
- [ ] テスト：上位1位が `relcalc`（信頼性の計算）、40件、初出点累計が全体の65%以上。
- [ ] 実装：forecast.py の family（history.json）で「初出」を判定。穴埋めは `{ア}` に正答語を入れた完成文、正誤は正しい選択肢と誤り選択肢を正答とともに出す。
- [ ] テスト通過 → コミット。

### Task 2: カード本文と検査（notes.json, check_notes.py）
**Files:** Create `senro/data/notes.json`, `senro/tools/check_notes.py`.
**Produces:** `{schema:1, order:[themeId...], themes:{id:{points:[{t,src,note?}], traps:[{wrong,right,src}]}}}`。`order` は rank() のうちカードのあるテーマ。
- [ ] check_notes.py：上記 Global Constraints を全部検査。数値（`\d+(\.\d+)?`）と英字語（`[A-Za-zＡ-Ｚａ-ｚ]{2,}` をNFKC）が根拠材料に含まれるか。
- [ ] 40テーマのカードを材料から書く（10テーマごとに check を通す）。
- [ ] 全件通過 → 読み直し → コミット。

### Task 3: 解答後・頻出テーマページの表示（index.html）
**Files:** Modify `senro/index.html`. Test: scratch `check_notes.js`.
**Consumes:** notes.json。**Produces:** `DB.notes`、`noteHTML(themeId, open)`、`hasNote(themeId)`。
- [ ] テスト：誤答で `.note[open]` が出る／全正解で閉じる／カード無しテーマで `.note` 無し／テーマ行の「要点」ボタンで開閉／notes.json を 404 にしても例外なし／直前パック見出しに「試験2週間前から」／360px で横スクロールなし。
- [ ] 実装 → 通過 → 既存チェック通過 → コミット。

### Task 4: 今日の学習「テーマで固める」とすきま学習のテーマまとめ
**Files:** Modify `senro/index.html`. Test: scratch `check_focus.js`.
**Produces:** `focusThemes(n)` → 優先テーマ（未習熟が先）、session key `review:focus:<theme>`（origin "home"）、カード画面 View.name `"note"`。
- [ ] テスト：今日の学習に3テーマ、1位は relcalc／押すとカード画面→「解く」で全問セッション／中断でホーム・「続き」表示／全習熟で落ちない／quickIds の結果で同じテーマが連続。
- [ ] 実装 → 通過 → 既存チェック通過（ホーム高さ上限は必要なら見直し）→ コミット。

### Task 5: 仕上げ
- [ ] README に要点カードと notes_src.py / check_notes.py の使い方を追記。
- [ ] 全体レビュー（別エージェント、カードの正確さを含む）→ 指摘対応 → push、PR #11 の説明更新。
