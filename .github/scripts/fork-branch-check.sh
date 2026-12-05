#!/usr/bin/env bash
# Fork only: tell early whether this branch can still be merged into Mauro's main.
# Fails when a merge with upstream/main would conflict; warns when the branch is
# behind (rebase before opening a pull request).
#
# Environment
#   UPSTREAM_URL  where to fetch from (default: Mauro's repository)
set -euo pipefail

UPSTREAM_URL=${UPSTREAM_URL:-https://github.com/MauroDruwel/Smartschool-MCP.git}
summary=${GITHUB_STEP_SUMMARY:-/dev/null}

# Fetch into a ref instead of adding a remote: no change to .git/config.
git fetch --no-tags --quiet "$UPSTREAM_URL" +main:refs/remotes/upstream/main
short=$(git rev-parse --short upstream/main)

if ! git merge-base HEAD upstream/main >/dev/null 2>&1; then
  echo "::error::This branch shares no history with upstream/main ($short). Branch from upstream/main."
  exit 1
fi

ahead=$(git rev-list --count upstream/main..HEAD)
behind=$(git rev-list --count HEAD..upstream/main)
echo "Branch is $ahead commit(s) ahead of and $behind behind upstream/main ($short)."

if out=$(git merge-tree --write-tree --name-only HEAD upstream/main 2>&1); then
  echo "Merges cleanly into upstream/main."
  {
    echo "### Fork branch check"
    echo "- ahead of upstream/main: $ahead, behind: $behind"
    echo "- merge with upstream/main (\`$short\`): clean"
  } >>"$summary"
  if [ "$behind" -gt 0 ]; then
    echo "::warning::Branch is $behind commit(s) behind upstream/main. Rebase on upstream/main before opening a pull request."
  fi
else
  # Output: tree id, then the conflicted file names, then a blank line, then messages.
  files=$(printf '%s\n' "$out" | awk 'NR > 1 && /^$/ { exit } NR > 1 { print }')
  echo "::error::A merge with upstream/main ($short) conflicts in: $(printf '%s' "$files" | tr '\n' ' ')"
  {
    echo "### Fork branch check"
    echo "- ahead of upstream/main: $ahead, behind: $behind"
    echo "- merge with upstream/main (\`$short\`): **conflict**"
    printf '%s\n' "$files" | sed 's/^/  - `/; s/$/`/'
  } >>"$summary"
  exit 1
fi
