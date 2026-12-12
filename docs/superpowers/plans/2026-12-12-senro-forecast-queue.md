# 線路設備ドリル 出題予想・すきま学習・ホーム整理 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 小問ごとの出題予想（予想度1〜3）にもとづき、習熟していない予想の高い問題から出す「すきま学習」を作り、ホームを整理する。
**Architecture:** `senro/tools/forecast.py` が `senro/data/forecast.json` を生成。`senro/index.html` が任意読み込みし、習熟（連続正解）と優先キューを計算、UI を再構成。
**Tech Stack:** Python 3（生成）、素の HTML/CSS/JS、Playwright（検証）。
**Spec:** `docs/superpowers/specs/2026-12-12-senro-forecast-queue-design.md`

## Global Constraints
- `senro/` のみ変更。localStorage `senro-drill-v1` の既存項目は意味を変えない（`stats[id].streak` の追加のみ。無い記録は last===1 なら 1）。
- forecast.json / themes.json が読めなくても従来機能は動く。
- 予想度には根拠ラベルを必ず添える。
- 既存の配色トークンと部品を使い、ライト/ダーク・幅360pxで崩れない。押せる要素は高さ44px以上（ホーム・すきま学習の主要ボタン）。

## Review Focus
- 古い記録（streak なし）を読み込んだ状態 → 習熟数が「最後が正解＝1回」として計算され、エラーにならない。（Task 2）
- 全問習熟済み・候補0件 → すきま学習ボタンは無効化し理由を表示。（Task 3）
- バックアップ読み込み後 → 習熟率が新しい記録で再計算される。（Task 3：render 経由で毎回算出）
- テーマから始めた演習を終了 → テーマページへ戻る。（Task 3）
- forecast.json 404 → ホーム・テーマページとも従来表示、予想欄は出さない。（Task 2）

---
### Task 1: 出題予想データ
**Files:** Create `senro/tools/forecast.py`, `senro/data/forecast.json`
**Produces:** `{ schema:1, nextRound:2, parts:{ "<回>:<大問>-<小問>": { s:number, star:1|2|3, why:string[] } } }`
スコア s（テーマ t、全 N=10 回、次回の回区分 r=2）:
- 出題割合 count/N
- 区分加点：◎ +0.15、△ +0.10（JS と同じ判定。△ = count≥4、gap≥max(3,round(N/count))、gap≤2×round(N/count)）
- 回の偏り：a=第r回の出題回数、b=他方 → +0.6×((a+1)/(a+b+2) − 0.5)。a−b≥2 なら why「第2回に多い」、b−a≥2 なら「第2回は少なめ」
- 問題番号の定番：t が同じ問題番号で 5 回以上 → +0.15、why「問X(Y)の定番」
- くり返し：同じテーマの別の回に、正解語句が同じ穴埋め、または類似度0.75超の文がある → +0.10、why「くり返し出る語句・文」
- ◎/△ は why 先頭に「◎ほぼ毎回」「△ご無沙汰」
- star：解答数で重み付けしたスコア順位の上位25%=3、次の35%=2、他=1
- [ ] 検証 `check_forecast.py`（全小問あり・star 比率 3:22〜28%、2:32〜38%・why 非空・tension の小問が star 3）を書き FAIL を確認 → 実装 → PASS → commit

### Task 2: 読み込み・習熟・優先キュー
**Files:** Modify `senro/index.html`
**Produces:** `DB.fc`（parts）、`fcOf(id) -> {s,star,why}|null`、`streakOf(st)`、`isMastered(id)`（streak≥2）、`record` が streak を更新、`quickIds(n) -> string[]`、`masteryByStar() -> {3:{m,t},2:{…},1:{…}}`
quickIds の順：未習熟の解答を (star 降順, 区分 最後に間違い0/未解答1/1回正解2, s 降順, DB.order 順) で並べ、選んだ解答と同じ小問の未習熟解答をまとめて追加し、n 以上で止める。
- [ ] check_ui.js に検証を追加（FAIL 確認）：fcOf が全解答で非 null、streak 更新（正→1、正→2で習熟、誤→0）、streak なしの古い記録で isMastered が false・streakOf=1、quickIds(5) 先頭が star3、同一小問の解答が連続、forecast.json 404 でホーム表示・エラーなし → 実装 → PASS → commit

### Task 3: 画面
**Files:** Modify `senro/index.html`
- ホーム順：見出し → 続きから → 今日の学習 → 学習状況 → 復習（分野別は details で折りたたみ）→ 試験回（1行一覧）→ 得点推移 → バックアップ → 注意書き。旧「頻出テーマで学ぶ」入口カードは今日の学習へ統合。
- 今日の学習：主ボタン「すきま 5問」「すきま 10問」（`startReview("quick", n)`、キー `review:quick`、新規開始で上書き）、予想度別の習熟バー（3段）、「頻出テーマ一覧」ボタン。候補0件ならボタン無効＋「予想の高い問題はすべて習熟しました」。
- 予想度表示：マークシート風の3つの丸（塗り＝予想度）＋ラベル。問題画面の見出しと、すきま/テーマ演習中に表示。
- 試験回：1行（短い回名・実施年月、進捗バー、最高点、「一問ずつ」「本番」）。
- テーマページ：各行に「予想度3 n問・習熟 m」を追記。
- セッションに `origin`（"themes"|"home"）を持たせ、中断・結果画面の戻り先にする。
- [ ] check_t3.js を更新・追加（FAIL 確認）：今日の学習がホーム最初の学習セクション、すきま5で runner に入り出題数≥5、中断で続きから表示、テーマ演習の中断でテーマページへ戻る、全習熟時ボタン無効、ホーム高さが従来の半分以下（375px で < 2300px）、360px 横スクロールなし → 実装 → PASS → スクリーンショット確認 → README 追記 → commit・push
