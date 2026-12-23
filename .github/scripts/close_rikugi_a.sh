#!/usr/bin/env bash
# 無線工学Aドリルの公開終了：問題データを全ブランチの履歴から取り除き、作り方（画面・ツール）は knowhow/rikugi-a/ に残す。
# 使い方: close_rikugi_a.sh [--dry-run]   リポジトリ直下で、全ブランチを取得した状態（fetch-depth: 0）で実行する。
#   --dry-run … 手元で書き換えて確認するだけで、GitHub には送らない。
# ほかのドリルのファイルとコミットは残る（データが入ったコミットより後は、コミットの番号だけ変わる）。何度実行しても同じ結果になる。
set -euo pipefail
DATA=(rikugi-a/data rikugi-a/img rikugi-a/src)
DRY=""; [ "${1:-}" = "--dry-run" ] && DRY=1
export FILTER_BRANCH_SQUELCH_WARNING=1
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

# データを履歴に含むブランチを探す（main は必ず対象）
targets=()
while read -r b; do
  [ "$b" = HEAD ] && continue
  [ -n "$(git rev-list -1 "refs/remotes/origin/$b" -- "${DATA[@]}")" ] && targets+=("$b")
done < <(git for-each-ref --format='%(refname:lstrip=3)' refs/remotes/origin/)
if [ ${#targets[@]} -eq 0 ]; then echo "削除済みです"; exit 0; fi
echo "対象のブランチ: ${targets[*]}"
git checkout -q --detach
declare -A old
for b in "${targets[@]}"; do old[$b]=$(git rev-parse "refs/remotes/origin/$b"); git update-ref "refs/heads/$b" "${old[$b]}"; done

# 1) main に「公開終了」ページと作り方の控えを入れる
git checkout -q main
if [ -d rikugi-a/data ]; then
  before=$(git ls-files | grep -v '^rikugi-a/' | grep -v '^knowhow/' | xargs -d '\n' git ls-files -s | sha256sum)
  mkdir -p knowhow/rikugi-a
  cp rikugi-a/index.html knowhow/rikugi-a/app.html
  cp rikugi-a/data/themes.json rikugi-a/data/forecast.json knowhow/rikugi-a/   # テーマの分け方と出題間隔の統計（問題文は含まない）
  git ls-files rikugi-a/tools | grep -v __pycache__ | while read -r f; do mkdir -p "knowhow/$(dirname "$f")"; cp "$f" "knowhow/$f"; done
  git rm -rq rikugi-a
  mkdir -p rikugi-a
  cat > rikugi-a/index.html <<'EOF'
<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive,nosnippet,noimageindex"><meta name="referrer" content="no-referrer"><title>無線工学Aドリル</title></head>
<body style="font-family:sans-serif;max-width:640px;margin:40px auto;padding:0 16px">
<h1>無線工学Aドリル</h1><p>このドリルの公開は終了しました。</p></body></html>
EOF
  git add rikugi-a knowhow
  git commit -q -m "無線工学Aドリルの公開終了：問題データを削除し、作り方を knowhow/ に残す"
  after=$(git ls-files | grep -v '^rikugi-a/' | grep -v '^knowhow/' | xargs -d '\n' git ls-files -s | sha256sum)
  [ "$before" = "$after" ] || { echo "ほかのファイルが変わったため中止"; exit 1; }
fi

# 2) 過去のコミットからもデータを取り除く
refs=(); for b in "${targets[@]}"; do refs+=("refs/heads/$b"); done
tree=$(git rev-parse 'main^{tree}')
first=$(git rev-list --reverse --topo-order "${refs[@]}" -- "${DATA[@]}" | sed -n 1p)   # データが最初に入ったコミット。これより前は書き換えない
git filter-branch -f --index-filter "git rm -r -q --cached --ignore-unmatch -- ${DATA[*]}" -- "${refs[@]}" "^$first^" > /dev/null
[ "$(git rev-parse 'main^{tree}')" = "$tree" ] || { echo "main の中身が変わったため中止"; exit 1; }
for b in "${targets[@]}"; do
  [ -z "$(git rev-list -1 "refs/heads/$b" -- "${DATA[@]}")" ] || { echo "$b にデータが残っているため中止"; exit 1; }
done

# 3) 送る（実行中に誰かが更新していたら送らず、次の定期実行でやり直す）
for b in "${targets[@]}"; do
  echo "$b: ${old[$b]:0:7} → $(git rev-parse --short "refs/heads/$b")"
  [ -n "$DRY" ] || git push --force-with-lease="refs/heads/$b:${old[$b]}" origin "refs/heads/$b:refs/heads/$b"
done
[ -z "$DRY" ] && echo "削除しました" || echo "予行のため送っていません"
