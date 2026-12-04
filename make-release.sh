#!/usr/bin/env bash
# Build dist/runbot-watch.tar.gz, the file to attach to a GitHub release.
set -euo pipefail
cd "$(dirname "$0")"
version="$(cat VERSION)"
rm -rf dist && mkdir -p dist/runbot-watch
cp -r runbot_watch.py ui.html install.sh README.md CHANGELOG.md LICENSE VERSION sounds hooks dist/runbot-watch/
find dist -name __pycache__ -prune -exec rm -rf {} +
tar -czf dist/runbot-watch.tar.gz -C dist runbot-watch
rm -rf dist/runbot-watch
echo "built dist/runbot-watch.tar.gz (v$version)"
echo "publish:  gh release create v$version dist/runbot-watch.tar.gz --title v$version --notes-file <CHANGELOG section>"
