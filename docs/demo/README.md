# Demo GIF

`../demo.gif` (shown at the top of the README) is recorded with fake data:
`fake_runbot.py` serves four made-up bundles (running, failed, warnings,
green) and the app runs in a temporary HOME, so nothing real is shown.

```bash
docs/demo/make-demo.sh          # CHROME=/path/to/chrome if not /usr/bin/google-chrome
```

It needs python3, node + npm, ffmpeg and Chrome. `record.js` is the script of
what is shown: edit it to change the demo.
