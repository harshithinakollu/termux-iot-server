"""Small LAN telemetry collector for Python 3.10+."""
import hmac
import json
import os
import re
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,31}")
DB = os.getenv("IOT_DB", "telemetry.db")


def validate(data):
    if not isinstance(data, dict):
        raise ValueError
    node = data.get("device")
    values = data.get("metrics")
    if not isinstance(node, str) or not NAME.fullmatch(node):
        raise ValueError
    if not isinstance(values, dict) or not 1 <= len(values) <= 16:
        raise ValueError
    for key, value in values.items():
        if not NAME.fullmatch(key) or type(value) not in (float, int) or not -1e12 <= value <= 1e12:
            raise ValueError
    return node, json.dumps(values)


def initialize():
    with sqlite3.connect(DB) as db:
        db.execute("CREATE TABLE IF NOT EXISTS readings(id INTEGER PRIMARY KEY, device TEXT, ts INTEGER, metrics TEXT)")


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, obj):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        origin = os.getenv("IOT_ORIGIN")
        if origin and origin == self.headers.get("Origin"):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.reply(200, {})

    def authorized(self):
        header = self.headers.get("Authorization", "").encode()
        return hmac.compare_digest(header, b"Bearer " + self.server.token)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"ok": True})
        if not self.authorized():
            return self.reply(401, {"error": "unauthorized"})
        if self.path != "/api/readings":
            return self.reply(404, {})
        with sqlite3.connect(DB) as db:
            rows = db.execute("SELECT device,ts,metrics FROM readings ORDER BY id DESC LIMIT 500").fetchall()
        self.reply(200, [dict(device=d, ts=t, metrics=json.loads(m)) for d,t,m in reversed(rows)])

    def do_POST(self):
        if not self.authorized():
            return self.reply(401, {"error": "unauthorized"})
        if self.path != "/api/readings":
            return self.reply(404, {})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 1 <= size <= 4096:
                raise ValueError
            node, metrics = validate(json.loads(self.rfile.read(size)))
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "invalid reading"})
        with sqlite3.connect(DB) as db:
            db.execute("INSERT INTO readings(device,ts,metrics) VALUES(?,?,?)",
                       (node, time.time_ns() // 1000000, metrics))
            db.execute("DELETE FROM readings WHERE id <= (SELECT MAX(id)-10000 FROM readings)")
        self.reply(201, {"saved": True})


def create(host, port, token):
    if not re.fullmatch(r"[A-Za-z0-9_-]{24,128}", token):
        raise ValueError("Set IOT_TOKEN to a random 24–128 character URL-safe key")
    initialize()
    server = ThreadingHTTPServer((host, port), Handler)
    server.token = token.encode()
    return server


if __name__ == "__main__":
    with create(os.getenv("IOT_HOST", "127.0.0.1"), 8080, os.getenv("IOT_TOKEN", "")) as app:
        print("Listening on", app.server_address, flush=True)
        app.serve_forever()
