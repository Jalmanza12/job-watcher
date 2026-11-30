#!/bin/zsh
# Starts the "Mac pipeline" workflow (mac.yml) on GitHub, which then runs on
# this Mac's self-hosted runner. Called by launchd (scripts/com.jobwatcher.trigger.plist)
# at 8:30, 12:30 and 17:30 local time; launchd also runs a missed time after the
# Mac wakes. Skips if a Mac run already started in the last 3 hours, so wake
# catch-ups never pile up.
GH=/opt/homebrew/bin/gh
REPO=Jalmanza12/job-watcher
LAST=$($GH run list -R $REPO --workflow mac.yml --limit 1 --json createdAt -q '.[0].createdAt' 2>/dev/null)
if [[ -n "$LAST" ]]; then
  AGE=$(( $(date -u +%s) - $(date -j -u -f "%Y-%m-%dT%H:%M:%SZ" "$LAST" +%s) ))
  if (( AGE < 10800 )); then
    echo "$(date -u +%FT%TZ) skip: last Mac run started ${AGE}s ago"
    exit 0
  fi
fi
$GH workflow run mac.yml -R $REPO && echo "$(date -u +%FT%TZ) started Mac pipeline"
