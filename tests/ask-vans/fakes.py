"""假的島、假的 Router，和執行 submit.py 的學生。步驟和回應照島的交件 API 和 Router 的 OAuth。"""

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

SCRIPT = Path(__file__).parents[2] / "Teacher/ask-vans/scripts/submit.py"
NONCE = "secret-nonce"
CODE = "secret-code"
ID_TOKEN = "secret.id.token"
GRADED = {
    "state": "graded",
    "message": "老闆收到了！這次用島上暱稱「小明」交件。這次平均差 2.70 元，比老方法進步 10%。星星 2 顆（共 3 顆）。",
    "warnings": ["這一句 message 已經說過"],
}


class FakeServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), FakeHandler)
        self.url = f"http://127.0.0.1:{self.server_port}"
        self.nonce_reply: tuple[int, object] = (200, {"state": "ready", "nonce": NONCE, "message": "可以確認身分了。"})
        self.submission_reply: tuple[int, object] = (200, GRADED)
        self.token_reply: tuple[int, object] | None = None
        self.authorize_error = ""
        self.requests: list[str] = []
        self.sha256 = ""
        self.authorization: dict[str, str] = {}
        self.submitted = b""

    def handle_error(self, request: object, client_address: object) -> None:
        pass


class FakeHandler(BaseHTTPRequestHandler):
    server: FakeServer

    def log_message(self, *args: object) -> None:
        pass

    def reply(self, answer: tuple[int, object], headers: dict[str, str] | None = None) -> None:
        status, content = answer
        data = content if isinstance(content, bytes) else json.dumps(content).encode()
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        self.server.requests.append(url.path)
        if url.path != "/router/oauth/authorize":
            return self.reply((404, b"not found"))
        query = {name: values[0] for name, values in parse_qs(url.query).items()}
        self.server.authorization = query
        answer = {"error": self.server.authorize_error} if self.server.authorize_error else {"code": CODE}
        location = f"{query['redirect_uri']}?{urlencode({**answer, 'state': query['state']})}"
        self.reply((302, b""), {"Location": location})

    def do_POST(self) -> None:
        url = urlsplit(self.path)
        self.server.requests.append(url.path)
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if url.path == "/router/oauth/token":
            return self.reply(self.server.token_reply or self.token(body))
        if self.headers["Origin"] or self.headers["Content-Type"] != "application/json" or url.query != "station=market":
            return self.reply((403, {"state": "refused", "message": "請求不對"}))
        if url.path == "/api/program/nonce":
            self.server.sha256 = json.loads(body)["sha256"]
            return self.reply(self.server.nonce_reply)
        if url.path == "/api/program/submissions":
            same_file = hashlib.sha256(body).hexdigest() == self.server.sha256
            fits = same_file and self.headers["Authorization"] == f"Bearer {ID_TOKEN}"
            self.server.submitted = body
            return self.reply(self.server.submission_reply if fits else (401, {"state": "signed_out", "message": "身分不對"}))
        return self.reply((404, b"not found"))

    def token(self, body: bytes) -> tuple[int, object]:
        fields = {name: values[0] for name, values in parse_qs(body.decode()).items()}
        asked = self.server.authorization
        digest = hashlib.sha256(fields["code_verifier"].encode()).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        expected = {
            "response_type": "code",
            "client_id": "island-submit",
            "scope": "openid student",
            "nonce": NONCE,
            "code_challenge_method": "S256",
        }
        fits = (
            {name: asked[name] for name in expected} == expected
            and asked["code_challenge"] == challenge
            and fields["grant_type"] == "authorization_code"
            and fields["code"] == CODE
            and fields["client_id"] == "island-submit"
            and fields["redirect_uri"] == asked["redirect_uri"]
        )
        return (200, {"id_token": ID_TOKEN}) if fits else (400, {"error": "invalid_grant"})


def make_browser(folder: Path) -> Path:
    """假的瀏覽器：只把要打開的網址記下來。真的瀏覽器不會打開。"""
    if os.name == "nt":
        browser = folder / "browser.cmd"
        browser.write_text('@echo %1> "%~dp0opened.txt"\n', encoding="ascii")
    else:
        browser = folder / "browser"
        browser.write_text('#!/bin/sh\necho "$1" > "$(dirname "$0")/opened.txt"\n', encoding="ascii")
        browser.chmod(0o755)
    return browser


class Student:
    def __init__(self, project: Path, browser: Path, server_url: str) -> None:
        self.project = project
        self.opened = browser.with_name("opened.txt")
        self.env = {
            **os.environ,
            "BROWSER": str(browser),
            "VANS_ISLAND_URL": server_url,
            "VANS_ROUTER_URL": f"{server_url}/router",
        }
        self.process: subprocess.Popen[bytes] | None = None
        self.output = ""

    def start(self, *, wait_seconds: float | None = None, file: str = "線性回歸/交件檔.json") -> None:
        command = [sys.executable, str(SCRIPT), "market", file]
        if wait_seconds is not None:  # 只有測試會改等待的時間
            code = (
                "import sys; sys.path.insert(0, sys.argv.pop(1)); import submit; "
                "submit.WAIT_SECONDS = float(sys.argv.pop(1)); sys.exit(submit.main())"
            )
            command = [sys.executable, "-B", "-c", code, str(SCRIPT.parent), str(wait_seconds), *command[2:]]
        self.process = subprocess.Popen(command, cwd=self.project, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def local_url(self) -> str:
        """程式印出來的本機網址。"""
        while line := self.process.stdout.readline().decode("utf-8"):
            self.output += line
            if found := re.search(r"http://127\.0\.0\.1:\d+/", line):
                return found[0]
        raise AssertionError(f"沒有印出網址：{self.output}")

    def press_continue(self) -> str:
        """打開程式印的網址，在 Router 按「繼續」。回傳瀏覽器最後看到的網頁。"""
        return visit(self.local_url())

    def finish(self) -> int:
        rest, _ = self.process.communicate(timeout=20)
        self.output += rest.decode("utf-8").replace("\r\n", "\n")
        return self.process.returncode

    def close(self) -> None:
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.communicate()


def visit(url: str) -> str:
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        with error:
            return error.read().decode("utf-8")


def wait_for(path: Path) -> str:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if path.exists() and (text := path.read_text(encoding="utf-8").strip()):
            return text
        time.sleep(0.05)
    raise AssertionError(f"沒有等到 {path.name}")
