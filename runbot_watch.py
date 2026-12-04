#!/usr/bin/env python3
"""Watch runbot bundles and play a sound when they go red, orange or green.

Usage: runbot-watch [--port 8787]
Serves a local UI on http://127.0.0.1:<port> and polls runbot in the background.
"""
import argparse
import datetime
import json
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG_PATH = Path.home() / ".config/runbot-watch/config.json"
STATE_PATH = Path.home() / ".local/state/runbot-watch/state.json"

DEFAULT_CONFIG = {
    "runbot_url": "https://runbot.odoo.com",
    "project_id": 1,
    "interval_minutes": 5,
    "notify_warn": True,
    "notify_success": True,
    "sound_fail": "",  # empty = built-in sounds/failure.mp3
    "sound_success": "",  # empty = built-in sounds/success.mp3
    "discord_webhook": "",
    "push_suffix": "",  # git hook: only watch pushed branches ending with one of these (comma separated)
    "github_login": "",  # sync: watch the bundles of this user's open (or draft) PRs
    "git_repos": "",  # sync: local repos (comma separated paths) whose branches are matched against runbot
    "branches": [],
}
FINISHED_STATES = ("running", "done")  # "running" = tests over, the db is kept alive
FAILED_RESULTS = ("ko", "killed")
GITHUB_REPOS = ("odoo/odoo", "odoo/enterprise")
SYNC_MAX_AGE = datetime.timedelta(days=14)  # local branches: only bundles with a batch this recent

lock = threading.Lock()
wake = threading.Event()


def load_json(path, default):
    try:
        return {**default, **json.loads(path.read_text())}
    except (OSError, ValueError):
        return dict(default)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


config = load_json(CONFIG_PATH, DEFAULT_CONFIG)
state = load_json(STATE_PATH, {})  # branch -> last known status


# ---------------------------------------------------------------- runbot

def api(path, **params):
    url = f"{config['runbot_url'].rstrip('/')}/runbot/api/{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "runbot-watch"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def batch_status(batch):
    """Return (status, triggers) of a batch: status is running/ko/warn/ok."""
    triggers = []
    for slot in batch.get("slots", []):
        build = slot.get("build")
        if not build or slot.get("skipped"):
            continue
        triggers.append({
            "name": slot["trigger"]["name"],
            "state": build["global_state"],
            "result": build["global_result"],
            "url": f"{config['runbot_url'].rstrip('/')}/runbot/build/{build['id']}",
        })
    if any(t["result"] in FAILED_RESULTS for t in triggers):
        return "ko", triggers  # red is red, no need to wait for the others
    finished = batch["state"] == "done" or (
        batch["state"] != "preparing" and triggers
        and all(t["state"] in FINISHED_STATES for t in triggers)
    )
    if not finished:
        return "running", triggers
    if any(t["result"] == "warn" for t in triggers):
        return "warn", triggers
    return "ok", triggers


def poll():
    branches = list(config["branches"])
    if not branches:
        return
    bundles = api("bundle/" + ",".join(branches), project_id=config["project_id"])
    by_name = {b["name"]: b for b in bundles}
    batch_ids = [str(b["last_batch"]["id"]) for b in bundles if b.get("last_batch")]
    batches = {b["id"]: b for b in api("batch/" + ",".join(batch_ids), depth=0, logs="none")} if batch_ids else {}

    for name in branches:
        bundle = by_name.get(name)
        with lock:
            old = state.get(name, {})
        if not bundle or not bundle.get("last_batch"):
            new = {"status": "missing", "updated": time.time()}
        else:
            batch = batches.get(bundle["last_batch"]["id"])
            if not batch:
                continue
            status, triggers = batch_status(batch)
            new = {
                "status": status,
                "triggers": triggers,
                "batch_id": batch["id"],
                "batch_date": batch["create_date"],
                "url": f"{config['runbot_url'].rstrip('/')}/runbot/bundle/{bundle['id']}",
                "updated": time.time(),
                # first poll of a branch: do not ring for a batch that ended before we watched it
                "alerted_batch": old.get("alerted_batch", batch["id"] if status != "running" else None),
            }
            if status != "running" and new["alerted_batch"] != batch["id"]:
                new["alerted_batch"] = batch["id"]
                alert(name, status, triggers, new["url"])
        with lock:
            if name in config["branches"]:
                state[name] = new
    with lock:
        save_json(STATE_PATH, state)


def split_list(value):
    return [x.strip() for x in value.split(",") if x.strip()]


def github_pr_bundles():
    """Bundles of the open (draft included) PRs of the configured GitHub login."""
    login = config["github_login"].strip()
    if not login:
        return []
    query = f"is:pr is:open author:{login} " + " ".join(f"repo:{r}" for r in GITHUB_REPOS)
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode({"q": query, "per_page": 100})
    req = urllib.request.Request(url, headers={"User-Agent": "runbot-watch", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            items = json.load(resp)["items"]
    except urllib.error.HTTPError as e:
        if e.code == 422:
            raise RuntimeError(f"GitHub user {login!r} not found") from None
        if e.code in (403, 429):
            raise RuntimeError("GitHub rate limit reached, try again in a minute") from None
        raise
    prs = [f"{i['repository_url'].rsplit('/', 1)[1]}:{i['number']}" for i in items]
    return api("bundle", pr=",".join(prs)) if prs else []


def local_branch_bundles():
    """Bundles of the local branches (ending with the push suffix, if set) built on runbot recently."""
    suffixes = tuple(split_list(config["push_suffix"]))
    names = set()
    for repo in split_list(config["git_repos"]):
        out = subprocess.run(
            ["git", "-C", str(Path(repo).expanduser()), "for-each-ref", "--format=%(refname:short)", "refs/heads"],
            capture_output=True, text=True,
        )
        if out.returncode:
            raise RuntimeError(f"{repo}: {out.stderr.strip() or 'not a git repository'}")
        names.update(n for n in out.stdout.split() if not suffixes or n.endswith(suffixes))
    names = sorted(names)
    bundles = []
    for i in range(0, len(names), 50):
        bundles += api("bundle/" + ",".join(names[i:i + 50]), project_id=config["project_id"])
    limit = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - SYNC_MAX_AGE  # runbot dates are UTC
    return [
        b for b in bundles
        if b.get("last_batch")
        and datetime.datetime.strptime(b["last_batch"]["create_date"], "%Y-%m-%d %H:%M:%S") >= limit
    ]


def sync():
    """Watch the user's bundles found on runbot, return the names added and the errors met."""
    found, errors = [], []
    for label, source in (("GitHub PRs", github_pr_bundles), ("Local branches", local_branch_bundles)):
        try:
            found += source()
        except Exception as e:
            errors.append(f"{label}: {e}")
    names = sorted({
        b["name"] for b in found
        if not b.get("is_base") and b.get("project_id") == config["project_id"]
    })
    with lock:
        added = [n for n in names if n not in config["branches"]]
        config["branches"] += added
        save_json(CONFIG_PATH, config)
    if added:
        wake.set()
    return {"added": added, "errors": errors}


def poll_loop():
    while True:
        try:
            poll()
        except Exception as e:  # network hiccup, runbot down... try again next round
            print(f"poll failed: {e}", flush=True)
        wake.wait(config["interval_minutes"] * 60)
        wake.clear()


# ---------------------------------------------------------------- alerts

PLAYERS = (  # tried in order until one manages to play the file
    ["pw-play"], ["paplay"],  # mp3 needs libsndfile >= 1.1 (Ubuntu 24.04+)
    ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"], ["mpg123", "-q"],
    ["aplay", "-q"],  # wav only
)


def play(kind):
    path = config[f"sound_{kind}"]
    if not (path and Path(path).is_file()):  # empty, or a file that was moved
        path = str(HERE / "sounds" / ("success.mp3" if kind == "success" else "failure.mp3"))

    def run():
        for cmd in PLAYERS:
            if shutil.which(cmd[0]) and subprocess.run(
                [*cmd, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            ).returncode == 0:
                return
        print(f"no player could play {path}", flush=True)

    threading.Thread(target=run, daemon=True).start()


def discord(title, body, url):
    if not config["discord_webhook"]:
        return
    msg = {"username": "Runbot Watch", "content": f"**{title}**\n{body}\n<{url}>".replace("\n\n", "\n")}
    req = urllib.request.Request(
        config["discord_webhook"], data=json.dumps(msg).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "runbot-watch"},
    )
    try:
        urllib.request.urlopen(req, timeout=10)
    except Exception as e:
        print(f"discord failed: {e}", flush=True)


def notify(title, body, url, urgency):
    threading.Thread(target=discord, args=(title, body, url), daemon=True).start()
    if not shutil.which("notify-send"):
        return

    def run():
        res = subprocess.run(
            ["notify-send", "-a", "Runbot Watch", "-u", urgency, "--action=open=Open runbot", title, body],
            capture_output=True, text=True,
        )
        if res.returncode:  # e.g. no session bus: started outside the desktop session
            print(f"notify-send failed: {res.stderr.strip()}", flush=True)
        if res.stdout.strip() == "open":
            subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    threading.Thread(target=run, daemon=True).start()


def alert(branch, status, triggers, url, force=False):
    if status == "ok":
        if config["notify_success"] or force:
            notify(f"✅ {branch} is green", "All builds passed.", url, "normal")
            play("success")
        return
    if status == "warn" and not config["notify_warn"] and not force:
        return
    bad = [t["name"] for t in triggers if t["result"] in (FAILED_RESULTS if status == "ko" else ("warn",))]
    title = f"❌ {branch} failed" if status == "ko" else f"⚠️ {branch} has warnings"
    notify(title, ", ".join(bad), url, "critical")
    play("fail")


# ---------------------------------------------------------------- UI server

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, ctype="application/json", code=200):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.reply((HERE / "ui.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/state":
            with lock:
                self.reply({"config": config, "state": state})
        else:
            self.reply({"error": "not found"}, code=404)

    def do_POST(self):
        # only accept calls from our own page, not from other sites in the browser
        if self.headers.get("Content-Type") != "application/json":
            return self.reply({"error": "json only"}, code=415)
        data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or "{}")
        if self.path == "/api/sync":  # network calls, outside the lock
            return self.reply(sync())
        with lock:
            if self.path == "/api/branch/add":
                name = data.get("branch", "").strip()
                if name and name not in config["branches"]:
                    config["branches"].append(name)
            elif self.path == "/api/push":  # from the git pre-push hook
                name = data.get("branch", "").strip()
                suffixes = split_list(config["push_suffix"])
                if not name or (suffixes and not name.endswith(tuple(suffixes))):
                    return self.reply({"watched": False})
                if name not in config["branches"]:
                    config["branches"].append(name)
            elif self.path == "/api/branch/remove":
                name = data.get("branch")
                config["branches"] = [b for b in config["branches"] if b != name]
                state.pop(name, None)
                save_json(STATE_PATH, state)
            elif self.path == "/api/config":
                for key in DEFAULT_CONFIG:
                    if key in data and key != "branches":
                        config[key] = type(DEFAULT_CONFIG[key])(data[key])
            elif self.path == "/api/test-alert":
                status = data.get("status") if data.get("status") in ("ok", "warn", "ko") else "ko"
                fake = [{"name": "Enterprise Tests", "result": "ko" if status == "ko" else status}]
                url = f"{config['runbot_url'].rstrip('/')}/runbot"
                alert("test-branch-vpan", status, fake, url, force=True)
            elif self.path == "/api/test-sound":
                play("success" if data.get("kind") == "success" else "fail")
            elif self.path != "/api/refresh":
                return self.reply({"error": "not found"}, code=404)
            save_json(CONFIG_PATH, config)
        if self.path in ("/api/branch/add", "/api/push", "/api/refresh", "/api/config"):
            wake.set()
        self.reply({"ok": True})
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    save_json(CONFIG_PATH, config)
    threading.Thread(target=poll_loop, daemon=True).start()
    print(f"Runbot Watch on http://127.0.0.1:{args.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
