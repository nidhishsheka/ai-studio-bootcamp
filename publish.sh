#!/usr/bin/env bash
# Push this repo to GitHub and turn each day's branch into a pull request.
#
#   ./publish.sh            create PRs for Days 1-10 and merge them in order (prints PR links)
#   ./publish.sh --no-merge create the PRs only, so group-mates can review before you merge
#
# Needs: GitHub CLI (`brew install gh`, then `gh auth login`).
set -euo pipefail

REPO="${REPO:-ai-studio-bootcamp}"
MERGE=1
[[ "${1:-}" == "--no-merge" ]] && MERGE=0

BRANCHES=(feat/day01-setup feat/day02-tickets feat/day03-sql feat/day04-chat feat/day05-triager
          feat/day06-review feat/day07-vector-search feat/day08-ingestion feat/day09-retrieval feat/day10-rag)
TITLES=("Day 1: repo setup, .gitignore, .env.example, README"
        "Day 2: Ticket pydantic model, CSV loader and tests"
        "Day 3: vendor payments in Postgres, 10 SQL queries, insights"
        "Day 4: streaming CLI chatbot with token and cost logging"
        "Day 5: Ticket Triager with structured outputs and 20-sample eval"
        "Day 6: week 1 blog draft and quiz notes"
        "Day 7: FAQ vector search with Qdrant and hit-rate"
        "Day 8: PDF ingestion pipeline and chunking comparison"
        "Day 9: hybrid BM25 + dense retrieval, Tamil/English benchmark"
        "Day 10: RAG v1 with citations, refusal and guardrails")

command -v gh >/dev/null || { echo "Install GitHub CLI first: brew install gh && gh auth login"; exit 1; }
gh auth status >/dev/null 2>&1 || { echo "Run: gh auth login"; exit 1; }
USER_NAME="$(gh api user --jq .login)"

if ! gh repo view "$USER_NAME/$REPO" >/dev/null 2>&1; then
  gh repo create "$REPO" --public --description "VB Technologies AI Studio bootcamp work"
fi
git remote get-url origin >/dev/null 2>&1 || git remote add origin "https://github.com/$USER_NAME/$REPO.git"

git push -u origin main
for i in "${!BRANCHES[@]}"; do
  b="${BRANCHES[$i]}"
  git push -u origin "$b"
  if [[ $MERGE -eq 1 ]]; then base=main; else base="${BRANCHES[$((i-1))]:-main}"; [[ $i -eq 0 ]] && base=main; fi
  url="$(gh pr list --head "$b" --state all --json url --jq '.[0].url')"
  [[ -z "$url" ]] && url="$(gh pr create --base "$base" --head "$b" --title "${TITLES[$i]}" \
        --body "Bootcamp ${TITLES[$i]%%:*}. See the folder README/notes for details.")"
  if [[ $MERGE -eq 1 ]]; then
    gh pr merge "$url" --merge
  fi
  echo "${TITLES[$i]%%:*}  $url"
done
[[ $MERGE -eq 1 ]] && git switch main && git pull --ff-only origin main
echo "Done. Paste each PR link into your Daily Task Sheet row."
