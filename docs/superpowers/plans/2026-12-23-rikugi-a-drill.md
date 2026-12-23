# 無線工学Aドリル Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 一陸技「無線工学A」の過去5年14回・350問を解けるドリルを `rikugi-a/` に作る。

**Architecture:** PDFから問題文の下書き・図・原本画像・正答を機械で取り出し、手直しと解説を回ごとの元データに書いて JSON に組み立てる。画面は `system/index.html` を流用する。

**Tech Stack:** HTML/JS（1ファイル）、Python（PyMuPDF・Pillow は制作時のみ）、Playwright（画面確認）。

**Spec:** docs/superpowers/specs/2026-12-23-rikugi-a-drill-design.md

## Global Constraints

- 125点満点・75点合格・150分。A問題は1問5点、B問題は小問1点。
- 正答は正答PDFから機械で読み取り、元データには書かない。
- 出典と「解説は公式でない」旨を画面に出す。記録の保存先は `rikugi-a-drill-v1`。

## Review Focus

- B問題の選択肢は10個まである：10番も選べて採点される。
- B問題の正誤式は選択肢が「正しい・誤り」の2個：小問ごとの記述が表示される。
- 式の `<`・`>` が表示崩れやタグ混入を起こさない。
- 1つの小問だけ解いた回・途中の回を再開しても解答がずれない。
- 他ドリルのバックアップを読み込もうとしたら断る。

## Tasks

- [ ] 1. `rikugi-a/tools/extract.py`：PDF → 下書き・図・原本画像・正答。検査：14回すべて A20問＋B5問×5小問、正答45個。
- [ ] 2. 画面 `rikugi-a/index.html`：記法の表示、組合せ表、B問題、原本を見る。検査：Playwright で本番1回分を正答どおり解いて125点。
- [ ] 3. 元データ（手直し・分野・テーマ・解説）を新しい回から作り、`build.py` で JSON 化。検査 `check.py`：全350問に解説、空欄と小問の一致、選択肢数、正答の範囲、記法の閉じ忘れ、画像の実在。
- [ ] 4. `history.py`・`forecast.py`：古い回との突き合わせ、過去回での答え合わせ、予想問題ページ。
- [ ] 5. README・公開終了処理に追加、全体確認、PR。
