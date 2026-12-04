#!/usr/bin/env bash
# Regenerate docs/demo.gif: runs the app against a fake runbot (made-up
# branches, no network) in a temporary HOME, drives Chrome with Playwright,
# and turns the screenshots into a GIF with ffmpeg.
# Needs: python3, node + npm, ffmpeg, Google Chrome (or CHROME=/path/to/chrome).
set -euo pipefail
DEMO="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$DEMO/../.." && pwd)"
TMP="$(mktemp -d)"
trap 'kill $(jobs -p) 2>/dev/null || true; rm -rf "$TMP"' EXIT

# fake git repo whose branches the sync finds on the fake runbot
git init -q "$TMP/home/repo"
git -C "$TMP/home/repo" -c user.name=demo -c user.email=demo@example.com commit -q --allow-empty -m init
for b in master-receipt-qr-code-demo 18.0-fix-stock-forecast-demo master-kanban-quick-create-demo \
         19.0-fix-tax-rounding-demo 17.0-old-branch-demo; do
    git -C "$TMP/home/repo" branch "$b"
done
mkdir -p "$TMP/home/.config/runbot-watch" "$TMP/frames"
cat > "$TMP/home/.config/runbot-watch/config.json" <<JSON
{"runbot_url": "http://127.0.0.1:8790", "push_suffix": "-demo", "git_repos": "~/repo", "branches": []}
JSON

python3 "$DEMO/fake_runbot.py" &
HOME="$TMP/home" python3 "$ROOT/runbot_watch.py" --port 8799 &
sleep 2

(cd "$TMP" && npm init -y >/dev/null && PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm i -s playwright-core@1.49.1)
NODE_PATH="$TMP/node_modules" node "$DEMO/record.js" "$TMP/frames"

ffmpeg -loglevel error -y -f concat -safe 0 -i "$TMP/frames/list.txt" \
    -vf "fps=10,scale=900:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=full:max_colors=128[p];[b][p]paletteuse=dither=none:diff_mode=rectangle" \
    -loop 0 "$ROOT/docs/demo.gif"
echo "written $ROOT/docs/demo.gif"
