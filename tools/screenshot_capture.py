#!/usr/bin/env python3
"""
Open the real KRest window offscreen, send requests to a local sample API and
save the README screenshots. Called by tools/screenshots.sh with a throwaway
HOME; never run it with your real HOME (it writes sample data to
$XDG_DATA_HOME/krest).

Usage: screenshot_capture.py OUTDIR SUFFIX
"""
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT, SUFFIX = sys.argv[1], sys.argv[2]
WIDTH, HEIGHT = 1152, 720
PORT = 8080

USERS = [
    {"id": 1, "name": "Ada Lovelace", "email": "ada@example.com", "role": "admin", "active": True},
    {"id": 2, "name": "Alan Turing", "email": "alan@example.com", "role": "developer", "active": True},
    {"id": 3, "name": "Grace Hopper", "email": "grace@example.com", "role": "developer", "active": False},
]


class SampleApi(BaseHTTPRequestHandler):
    server_version = "sample-api/1.0"
    sys_version = ""

    def log_message(self, *args):
        pass

    def _send(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Request-Id", "7f3c9a12-5b1e-4d8a-9c61-2f0e8b4d1a77")
        self.send_header("Set-Cookie", "session=demo; Path=/; HttpOnly")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/users":
            self._send(200, {"page": 1, "per_page": 3, "total": 3, "data": USERS})
        elif path.startswith("/users/"):
            self._send(200, USERS[0])
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            data = {}
        self._send(201, {"id": 4, **data, "created_at": "2026-12-05T10:30:00Z"})


def start_server():
    global PORT
    for port in (8080, 8081, 8090, 0):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), SampleApi)
            PORT = server.server_address[1]
            break
        except OSError:
            continue
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def seed_data():
    """Write the neutral sample collection used in the screenshots."""
    from core.storage import StorageManager, data_dir

    def kv(key, value, enabled=True):
        return {"key": key, "value": value, "enabled": enabled}

    def req(rid, name, method, url, **extra):
        item = {"id": rid, "type": "request", "name": name, "method": method, "url": url,
                "params": [], "headers": [], "body_type": "none", "body_content": "",
                "auth_type": "none", "auth_data": {}}
        item.update(extra)
        return item

    bearer = {"auth_type": "bearer", "auth_data": {"token": "{{token}}"}}
    collections = [
        {
            "id": "sample-api", "type": "folder", "name": "Sample API",
            "items": [
                {
                    "id": "users", "type": "folder", "name": "Users",
                    "items": [
                        req("list-users", "List users", "GET", "{{baseUrl}}/users?page=1&per_page=3",
                            params=[kv("page", "1"), kv("per_page", "3")],
                            headers=[kv("Accept", "application/json"), kv("X-Trace", "on", False)], **bearer),
                        req("get-user", "Get user", "GET", "{{baseUrl}}/users/1",
                            headers=[kv("Accept", "application/json")], **bearer),
                        req("create-user", "Create user", "POST", "{{baseUrl}}/users",
                            headers=[kv("Content-Type", "application/json"), kv("Accept", "application/json")],
                            body_type="json",
                            body_content=json.dumps({"name": "Katherine Johnson", "email": "katherine@example.com",
                                                     "role": "developer", "active": True}, indent=2),
                            **bearer),
                        req("update-user", "Update user", "PUT", "{{baseUrl}}/users/3", **bearer),
                        req("delete-user", "Delete user", "DELETE", "{{baseUrl}}/users/3", **bearer),
                    ],
                },
                {
                    "id": "orders", "type": "folder", "name": "Orders",
                    "items": [
                        req("list-orders", "List orders", "GET", "{{baseUrl}}/orders", **bearer),
                        req("patch-order", "Ship order", "PATCH", "{{baseUrl}}/orders/42", **bearer),
                    ],
                },
            ],
        },
        {
            "id": "httpbin", "type": "folder", "name": "httpbin.org",
            "items": [
                req("hb-get", "Echo GET", "GET", "https://httpbin.org/get"),
                req("hb-post", "Echo POST", "POST", "https://httpbin.org/post"),
                req("hb-headers", "Request headers", "GET", "https://httpbin.org/headers"),
            ],
        },
    ]
    environments = [
        {"id": "local", "name": "Local", "variables": [
            kv("baseUrl", f"http://127.0.0.1:{PORT}"), kv("token", "demo-token-123")]},
        {"id": "staging", "name": "Staging", "variables": [
            kv("baseUrl", "https://staging.api.example.com"), kv("token", "{{stagingToken}}")]},
        {"id": "production", "name": "Production", "variables": [
            kv("baseUrl", "https://api.example.com"), kv("token", "")]},
    ]
    StorageManager.ensure_data_dir()
    for name, data in (("collections.json", collections), ("environments.json", environments),
                       ("session.json", {"active_env_id": "local", "layout_mode": "horizontal"})):
        with open(os.path.join(data_dir(), name), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)


def main():
    from core import i18n
    i18n.setup()
    start_server()
    seed_data()

    from PySide6.QtCore import QEventLoop, QPoint, QTimer
    from PySide6.QtGui import QColor, QIcon, QPainter, QPen
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    app.setApplicationName("KRest")
    app.setDesktopFileName("io.github.marleys439.krest")
    app.setWindowIcon(QIcon(os.path.join(ROOT, "data", "io.github.marleys439.krest.svg")))

    from core.models import RequestItem
    from ui.env_dialog import EnvironmentDialog
    from ui.main_window import MainWindow

    window = MainWindow()
    window.resize(WIDTH, HEIGHT)
    window.show()

    def wait(ms):
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def find(name, folders=None):
        for item in folders if folders is not None else window.collections:
            if isinstance(item, RequestItem):
                if item.name == name:
                    return item
            else:
                found = find(name, item.items)
                if found:
                    return found
        return None

    def send(name, tab):
        window._on_request_selected(find(name))
        window.request_panel.tabs.setCurrentIndex(tab)
        window._send_request()
        deadline = time.time() + 15
        while window.active_worker and not window.active_worker.isFinished() and time.time() < deadline:
            wait(50)
        wait(400)
        window.statusBar().clearMessage()
        wait(100)

    def save(pixmap, name):
        path = os.path.join(OUT, f"{name}{SUFFIX}.png")
        pixmap.save(path)
        print("saved", path, flush=True)

    wait(800)
    window.resize(WIDTH, HEIGHT)
    window.main_splitter.setSizes([215, WIDTH - 215])
    window.work_splitter.setSizes([450, WIDTH - 215 - 450])
    wait(200)

    send("List users", 0)
    save(window.grab(), "main")

    send("Create user", 2)
    save(window.grab(), "body")

    send("Get user", 3)
    shot = window.grab()
    dialog = EnvironmentDialog(window.environments, window.active_env_id, window)
    dialog.resize(720, 440)
    dialog.show()
    wait(500)
    dlg = dialog.grab()
    painter = QPainter(shot)
    painter.fillRect(shot.rect(), QColor(0, 0, 0, 70))
    top_left = QPoint((shot.width() - dlg.width()) // 2, (shot.height() - dlg.height()) // 2)
    painter.drawPixmap(top_left, dlg)
    painter.setPen(QPen(window.palette().mid().color(), 1))
    painter.drawRect(top_left.x() - 1, top_left.y() - 1, dlg.width() + 1, dlg.height() + 1)
    painter.end()
    save(shot, "environments")
    dialog.reject()

    app.quit()


if __name__ == "__main__":
    main()
    os._exit(0)
