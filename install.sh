#!/usr/bin/env bash
# Runbot Watch installer.
#   ./install.sh                       install (or update) the app, starts at login
#   ./install.sh --hook REPO [REPO...] add the pre-push hook to these git repos
#   ./install.sh --uninstall           remove the app (keeps your settings)
set -euo pipefail

SRC="$(cd "$(dirname "$0")" && pwd)"
APP="$HOME/.local/share/runbot-watch"
SERVICE="$HOME/.config/systemd/user/runbot-watch.service"
LAUNCHER="$HOME/.local/share/applications/runbot-watch.desktop"
PORT="${RUNBOT_WATCH_PORT:-8787}"

install_hooks() {
    [[ $# -gt 0 ]] || { echo "usage: $0 --hook REPO [REPO...]"; exit 1; }
    for repo in "$@"; do
        # the folder git really runs hooks from: respects core.hooksPath (set by
        # odoo's web tooling) and worktrees, which share their main repo's hooks
        if ! hooks="$(git -C "$repo" rev-parse --path-format=absolute --git-path hooks 2>/dev/null)"; then
            echo "skip $repo: not a git repository"
            continue
        fi
        target="$hooks/pre-push"
        if [[ -e "$target" ]] && ! grep -q "runbot-watch" "$target"; then
            echo "skip $repo: it already has a pre-push hook ($target)."
            echo "     add the content of $SRC/hooks/pre-push to it yourself."
            continue
        fi
        mkdir -p "$hooks"
        cp "$SRC/hooks/pre-push" "$target"
        chmod +x "$target"
        # hooks folder inside a source tree: hide the file from git status
        if top="$(git -C "$hooks" rev-parse --show-toplevel 2>/dev/null)"; then
            exclude="$(git -C "$top" rev-parse --path-format=absolute --git-common-dir)/info/exclude"
            line="/$(realpath --relative-to="$top" "$target")"
            mkdir -p "$(dirname "$exclude")"
            grep -qxF "$line" "$exclude" 2>/dev/null || echo "$line" >> "$exclude"
        fi
        echo "hook installed for $repo: $target"
    done
}

uninstall() {
    systemctl --user disable --now runbot-watch.service 2>/dev/null || true
    rm -rf "$APP" "$SERVICE" "$LAUNCHER"
    systemctl --user daemon-reload
    echo "Runbot Watch removed. Settings kept in ~/.config/runbot-watch (delete it to reset)."
    echo "Git hooks are left in place; they do nothing while the app is not running."
}

install_app() {
    for cmd in python3 curl notify-send systemctl; do
        command -v "$cmd" >/dev/null || echo "warning: '$cmd' not found, some features will not work"
    done

    if [[ "$SRC" != "$APP" ]]; then
        rm -rf "$APP"
        mkdir -p "$APP"
        cp -r "$SRC/runbot_watch.py" "$SRC/ui.html" "$SRC/sounds" "$SRC/hooks" "$SRC/install.sh" "$APP/"
        [[ -f "$SRC/VERSION" ]] && cp "$SRC/VERSION" "$APP/"
    fi

    mkdir -p "$(dirname "$SERVICE")" "$(dirname "$LAUNCHER")"
    cat > "$SERVICE" <<EOF
[Unit]
Description=Runbot Watch

[Service]
ExecStart=/usr/bin/env python3 $APP/runbot_watch.py --port $PORT
Restart=on-failure

[Install]
WantedBy=default.target
EOF

    cat > "$LAUNCHER" <<EOF
[Desktop Entry]
Type=Application
Name=Runbot Watch
Comment=Watch your runbot bundles
Exec=xdg-open http://127.0.0.1:$PORT
Icon=dialog-information
Categories=Development;
EOF

    systemctl --user daemon-reload
    systemctl --user enable runbot-watch.service >/dev/null 2>&1
    systemctl --user restart runbot-watch.service
    echo "Runbot Watch is running: http://127.0.0.1:$PORT (also in your app launcher)"
    echo "To watch branches automatically on push:"
    echo "  $APP/install.sh --hook PATH/TO/odoo PATH/TO/enterprise"
}

case "${1:-}" in
    --hook) shift; install_hooks "$@" ;;
    --uninstall) uninstall ;;
    "") install_app ;;
    *) echo "usage: $0 [--hook REPO...|--uninstall]"; exit 1 ;;
esac
