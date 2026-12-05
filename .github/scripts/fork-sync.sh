#!/usr/bin/env bash
# Fork only: merge MauroDruwel/Smartschool-MCP main into this fork's main.
#
# Exit codes
#   0   the fork is up to date, or upstream was merged, checked and pushed
#   10  merge conflict (nothing changed)
#   11  upstream changed .github/workflows; the workflow token may not push
#       those, so merge by hand (nothing changed)
#   12  lint, type check or tests failed on the merged result (nothing pushed)
#   13  the push was rejected
#
# Environment
#   UPSTREAM_URL  where to fetch from (default: Mauro's repository)
#   PUSH_REMOTE   remote to push to (default: origin)
#   PUSH_BRANCH   branch to push to (default: main)
#   DRY_RUN=1     merge and check, but do not push
#   REPORT_FILE   a message for a person is appended here when the exit code is not 0
set -euo pipefail

UPSTREAM_URL=${UPSTREAM_URL:-https://github.com/MauroDruwel/Smartschool-MCP.git}
PUSH_REMOTE=${PUSH_REMOTE:-origin}
PUSH_BRANCH=${PUSH_BRANCH:-main}
REPORT_FILE=${REPORT_FILE:-/dev/null}

report() { printf '%s\n' "$*" | tee -a "$REPORT_FILE"; }

# Fetch into a ref instead of adding a remote: no change to .git/config.
git fetch --no-tags --quiet "$UPSTREAM_URL" +main:refs/remotes/upstream/main
before=$(git rev-parse HEAD)
short=$(git rev-parse --short upstream/main)

if git merge-base --is-ancestor upstream/main HEAD; then
  echo "Fork is up to date with upstream/main ($short)."
  exit 0
fi
echo "upstream/main ($short) is $(git rev-list --count HEAD..upstream/main) commit(s) ahead."

base=$(git merge-base HEAD upstream/main) || {
  report "De fork en upstream hebben geen gemeenschappelijke geschiedenis meer. Synchroniseer met de hand."
  exit 10
}

# A merge that brings in workflow changes cannot be pushed with the workflow token.
workflows=$(git diff --name-only "$base" upstream/main -- .github/workflows)
if [ -n "$workflows" ]; then
  report "Upstream (\`$short\`) heeft workflowbestanden gewijzigd, en dat mag de workflow zelf niet pushen:"
  report ""
  printf '%s\n' "$workflows" | sed 's/^/- `/; s/$/`/' | tee -a "$REPORT_FILE"
  report ""
  report "Synchroniseer met de hand: \`git fetch upstream && git merge upstream/main && git push origin main\`."
  exit 11
fi

if ! git -c user.name="${GIT_AUTHOR_NAME:-fork-sync}" \
        -c user.email="${GIT_AUTHOR_EMAIL:-fork-sync@users.noreply.github.com}" \
        merge --no-edit -m "chore: sync main with upstream main ($short)" upstream/main >/dev/null; then
  conflicts=$(git diff --name-only --diff-filter=U)
  git merge --abort
  report "Mergen van upstream (\`$short\`) geeft een conflict in:"
  report ""
  printf '%s\n' "$conflicts" | sed 's/^/- `/; s/$/`/' | tee -a "$REPORT_FILE"
  report ""
  report "Los het op met de hand: \`git fetch upstream && git merge upstream/main\`."
  exit 10
fi

# Chained with && on purpose: set -e does not apply inside a function used in `if`.
run_checks() {
  command -v uv >/dev/null &&
    uv sync --extra dev &&
    uv run ruff check . &&
    uv run ruff format --check . &&
    uv run mypy smartschool_mcp/ &&
    uv run pytest -q
}
if ! run_checks; then
  git reset --hard --quiet "$before"
  report "Na het mergen van upstream (\`$short\`) falen lint, typecontrole of tests. Er is niets gepusht; zie het logboek van de run."
  exit 12
fi

if [ -n "${DRY_RUN:-}" ]; then
  echo "DRY_RUN: merged and checked $(git rev-parse --short HEAD), not pushing."
  git reset --hard --quiet "$before"
  exit 0
fi

if ! git push --quiet "$PUSH_REMOTE" "HEAD:refs/heads/$PUSH_BRANCH"; then
  git reset --hard --quiet "$before"
  report "De push naar \`$PUSH_BRANCH\` is geweigerd (beschermregel of rechten). Synchroniseer met de hand."
  exit 13
fi
echo "Merged upstream/main ($short) into $PUSH_BRANCH and pushed."
