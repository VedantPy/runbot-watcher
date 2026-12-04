# Runbot Watch

**Push and forget.** Runbot Watch keeps an eye on your
[runbot](https://runbot.odoo.com) bundles and tells you the moment they break,
instead of finding a red branch at the end of the day.

- ❌ **Red**: desktop notification + failure sound as soon as one build fails,
  without waiting for the rest of the batch.
- ⚠️ **Warnings**: notification + failure sound once all builds are over (can be
  turned off).
- ✅ **Green**: notification + success sound once all builds pass (can be turned off).
- 💬 **Discord** (optional): the same alerts posted to a Discord channel.

It runs in the background on your machine, starts at login, and has a small
web UI on http://127.0.0.1:8787 to manage the watched branches and settings.

## Requirements

Linux with systemd (Ubuntu, Fedora, ...), and:

- Python 3.8+ (standard library only, nothing to `pip install`)
- `curl`, `notify-send` (package `libnotify-bin` on Ubuntu)
- a player for the MP3 sounds: `pw-play` or `paplay` (Ubuntu 24.04+), or
  `ffplay` (package `ffmpeg`) / `mpg123` on older systems such as Ubuntu 22.04

These are already there on a standard Ubuntu desktop.

## Install

Download the latest release and run the installer:

```bash
curl -fsSL https://github.com/VedantPy/runbot-watch/releases/latest/download/runbot-watch.tar.gz | tar xz
./runbot-watch/install.sh
rm -rf runbot-watch   # optional: the app was copied to ~/.local/share/runbot-watch
```

Or download `runbot-watch.tar.gz` from the
[Releases](https://github.com/VedantPy/runbot-watch/releases) page, extract it,
and run `./install.sh` from the extracted folder.

The installer:

- copies the app to `~/.local/share/runbot-watch`,
- starts it as a user service that runs at login (`runbot-watch.service`),
- adds **Runbot Watch** to your app launcher, which opens the UI.

**Update:** download the new release and run `./install.sh` again. Your
branches and settings are kept.

**Uninstall:** `~/.local/share/runbot-watch/install.sh --uninstall`

## Setup

Open the UI (app launcher → **Runbot Watch**, or http://127.0.0.1:8787).

### 1. Watch your branches

Type a branch name (e.g. `master-fix-pos-receipt-vpan`) and click **Watch**.
Each bundle shows its status and one chip per build; click them to open runbot.
A branch stays watched across pushes: every new push alerts once. Remove it
with ✕.

### 2. Watch automatically when you push (recommended)

Install the git hook in the repos you push from:

```bash
~/.local/share/runbot-watch/install.sh --hook ~/src/odoo ~/src/enterprise
```

(use the paths of your own odoo and enterprise checkouts). Then in
**Settings**, set **Watch pushed branches ending with** to your suffix, e.g.
`-vpan`. Every push of a matching branch is now watched automatically, and git
prints a line so you know it worked:

```
runbot-watch: watching master-fix-pos-receipt-vpan
```

Good to know:

- The hook never blocks or slows a push, even when the app is not running.
- Worktrees share the hook of their main repo, so one install per repo is
  enough.
- It is installed where git really looks for hooks, including the folder set
  by Odoo's web tooling (`core.hooksPath`), and is hidden from `git status`.
- Several suffixes can be given, comma separated (`-vpan, -abc`). Empty
  means every pushed branch.

### 3. Discord (optional)

Discord webhooks only exist in server channels, not in group chats, so:

1. Create a server (**+** → *Create My Own*), free and private, or use an
   existing one, and a channel such as `#runbot-alerts`.
2. Channel settings → **Integrations** → **Webhooks** → **New Webhook** →
   **Copy Webhook URL**.
3. Paste it in **Discord webhook URL** in the settings and **Save**.

Keep the URL private: anyone who has it can post in the channel.

### 4. Test it

In **Settings → Test alert**, the ❌ / ⚠️ / ✅ buttons send a fake alert
(notification, sound and Discord) so you can check everything works. The ▶
buttons play the sounds only.

## Settings

| Setting | Default | |
| --- | --- | --- |
| Runbot URL | `https://runbot.odoo.com` | |
| Project id | `1` (R&D) | |
| Check every | 5 min | **Check now** forces a check |
| Watch pushed branches ending with | empty (all) | used by the git hook |
| Alert on warnings | on | |
| Alert when green | on | |
| Fail / success sound | built-in (`sounds/failure.mp3`, `sounds/success.mp3`) | path to your own `.mp3` or `.wav` |
| Discord webhook URL | empty (off) | |

Settings and the branch list are stored in
`~/.config/runbot-watch/config.json`.

## How it works

Every few minutes the app asks the
[runbot API](https://runbot.odoo.com/runbot/api) for the last batch of each
watched bundle (one request for all bundles, one for their builds). A batch
is red as soon as one build fails; otherwise it is finished once every build
is done (a "Run" build counts as finished while it keeps its database
running). Each batch alerts at most once, and a branch added while its last
batch is already finished does not alert for that old batch.

Alerts only go out while the app is running, so nothing is sent while your
machine is off.

## Troubleshooting

- **No `runbot-watch:` line when pushing**: the hook is not installed where git
  looks for it; run the `--hook` command again and check the path it prints.
- **"app not running" in the push output**: `systemctl --user restart runbot-watch`.
- **No sound**: click ▶ in the settings, then check the logs for `no player
  could play`; on Ubuntu 22.04 install `mpg123` (`sudo apt install mpg123`).
- **Logs**: `journalctl --user -u runbot-watch -n 50`
- **Another port**: `RUNBOT_WATCH_PORT=8800 ./install.sh`, and set the same
  variable for the hook.

## Make a release (maintainers)

```bash
echo 1.1.0 > VERSION
./make-release.sh          # builds dist/runbot-watch.tar.gz
gh release create v1.1.0 dist/runbot-watch.tar.gz --title v1.1.0 --generate-notes
```

The install command always fetches the latest release, so teammates never
need a new link.
