"""Fake runbot API for the demo GIF: made-up bundles, no network."""
import datetime
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

NOW = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def ago(hours):
    return (NOW - datetime.timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")


def slot(i, name, state="done", result="ok"):
    return {"trigger": {"name": name}, "skipped": False,
            "build": {"id": 1000 + i, "global_state": state, "global_result": result}}


TRIGGERS = ["Community Tests", "Enterprise Tests", "Style Check", "Upgrade", "Security Check", "Docs"]


def batch(bid, state, overrides):
    slots = []
    for i, name in enumerate(TRIGGERS):
        st, res = overrides.get(name, ("done", "ok"))
        slots.append(slot(bid * 10 + i, name, st, res))
    return {"id": bid, "state": state, "create_date": BUNDLE_DATES[bid], "slots": slots}


BUNDLES = {  # name -> (bundle id, batch id, hours ago)
    "master-receipt-qr-code-demo": (1, 101, 0.3),
    "18.0-fix-stock-forecast-demo": (2, 102, 2),
    "master-kanban-quick-create-demo": (3, 103, 5),
    "19.0-fix-tax-rounding-demo": (4, 104, 26),
}
BUNDLE_DATES = {b: ago(h) for (_, b, h) in BUNDLES.values()}
BATCHES = {
    101: batch(101, "running", {"Enterprise Tests": ("testing", "ok"), "Upgrade": ("pending", "ok"), "Docs": ("testing", "ok")}),
    102: batch(102, "done", {"Community Tests": ("done", "ko"), "Upgrade": ("done", "ko")}),
    103: batch(103, "done", {"Style Check": ("done", "warn")}),
    104: batch(104, "done", {}),
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        path = urlparse(self.path).path
        if path.startswith("/runbot/api/bundle/"):
            names = path.rsplit("/", 1)[1].split(",")
            data = [
                {"id": BUNDLES[n][0], "name": n, "project_id": 1, "is_base": False,
                 "last_batch": {"id": BUNDLES[n][1], "create_date": BUNDLE_DATES[BUNDLES[n][1]]}}
                for n in names if n in BUNDLES
            ]
        elif path.startswith("/runbot/api/batch/"):
            data = [BATCHES[int(i)] for i in path.rsplit("/", 1)[1].split(",") if int(i) in BATCHES]
        else:
            data = []
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


ThreadingHTTPServer(("127.0.0.1", 8790), Handler).serve_forever()
