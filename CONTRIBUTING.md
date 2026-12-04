# Contributing

Thanks for helping! Runbot Watch is small on purpose: one Python file
(standard library only), one HTML page and a shell installer.

## How to help

1. **Fork and clone**

   ```bash
   gh repo fork VedantPy/runbot-watcher --clone
   cd runbot-watcher
   ```

2. **Run it from your checkout** (no install needed). Stop the installed
   service first if you have one, so the port is free:

   ```bash
   systemctl --user stop runbot-watch   # only if installed
   python3 runbot_watch.py --port 8787
   ```

   Open http://127.0.0.1:8787. `ui.html` is read on every request: reload the
   page to see your changes. Restart the script after changing Python.

3. **Run the checks** (the same as CI):

   ```bash
   python3 -m py_compile runbot_watch.py
   pipx run ruff check runbot_watch.py      # or: pip install ruff && ruff check runbot_watch.py
   python3 -c "import re; print(re.search(r'<script>(.*)</script>', open('ui.html').read(), re.S).group(1))" > /tmp/ui.js && node --check /tmp/ui.js
   bash -n install.sh make-release.sh hooks/pre-push
   ```

   Then try your change in the UI. **Settings → Test alert** sends a fake
   alert, so you do not need a broken build to test notifications.

4. **Open a pull request** against `main`:
   - one change per commit, message like `runbot-watcher: what it does`,
     with a short body saying why;
   - add a line to the `Unreleased` section of `CHANGELOG.md`;
   - for UI changes, a screenshot in the PR helps a lot.

## Demo GIF

`docs/demo.gif` is recorded against a fake runbot, see
[docs/demo/README.md](docs/demo/README.md) to regenerate it.

## Reporting bugs

Open an issue with the bug template. Include the app version (`VERSION` file),
your distro, and the output of `journalctl --user -u runbot-watch -n 50`
(remove any Discord webhook URL from it).
