#!/usr/bin/env bash
# GitHub Pages を作り直す。Actions からの push だけでは Pages が更新されず、消したはずのデータが公開されたままになるため。
# 使い方: rebuild_pages.sh [消えているはずのファイル]   指定すると、公開ページから消える（404）まで最大10分確かめ、消えなければ失敗にする。
# 必要な環境変数: GH_TOKEN（pages: write）、GITHUB_REPOSITORY
set -euo pipefail
gh api -X POST "repos/$GITHUB_REPOSITORY/pages/builds" --jq '"Pages の作り直し: \(.status)"'
[ -n "${1:-}" ] || exit 0
url="https://${GITHUB_REPOSITORY%%/*}.github.io/${GITHUB_REPOSITORY#*/}/$1"
for i in $(seq 1 40); do
  c=$(curl -s -o /dev/null -w '%{http_code}' "$url?t=$(date +%s)")
  [ "$c" = 404 ] && { echo "公開ページから消えたことを確認しました"; exit 0; }
  sleep 15
done
echo "::error::公開ページにまだデータが残っています（応答 $c）"; exit 1
