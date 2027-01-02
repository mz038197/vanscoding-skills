# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""把交件檔送到凡思島：學生在瀏覽器按一次「繼續」，島就評分。每一站共用。

在學生專案的資料夾執行：uv run submit.py <站名> <交件檔>
結束碼：0 是島收下了，1 是沒有收下或送不出去，2 是參數不對。

身分證明和驗證碼只留在記憶體，不寫檔，也不印出來。程式不自己重交。
開發時用環境變數 VANS_ISLAND_URL 和 VANS_ROUTER_URL 換網址，例如接本機的島。
"""

import argparse
import base64
import hashlib
import json
import os
import secrets
import sys
import time
import webbrowser
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ISLAND_URL = os.environ.get("VANS_ISLAND_URL", "").rstrip("/")  # 島上線後，把正式網址填在這裡
ROUTER_URL = os.environ.get("VANS_ROUTER_URL", "https://ai.vanscoding.com").rstrip("/")
CLIENT_ID = "island-submit"
WAIT_SECONDS = 9 * 60  # 驗證碼和 AI 工具的指令都只有 10 分鐘，留時間說明原因
REQUEST_SECONDS = 20

CONFIRMED = "身分確認好了，請回到 VS Code 看結果。這一頁可以關掉。"
NOT_OPEN = "島還沒開放。"
NO_FILE = "找不到 `{}`。請先在實驗本產生交件檔，再交一次。"
UNREACHABLE = "暫時連不上。請等一下再交一次，或自己到島上上傳。"
NOT_CONFIRMED = "這次沒有確認到你的身分，所以沒有交出去。請再交一次，或自己到島上上傳。"
NO_ANSWER = (
    "沒有等到你按「繼續」，所以沒有交出去。網頁說課堂已結束，或沒有課堂可以繼續，就下次上課再補交。"
    "還在上課，可以再交一次，或自己到島上上傳。"
)


class Stop(Exception):
    """不能交了。內容是給學生看的原因和下一步。"""


class NoRedirect(HTTPRedirectHandler):
    """不跟著轉址走，身分證明才不會送到別的地方。"""

    def redirect_request(self, *args: object) -> None:
        return None


def post(url: str, content: bytes, content_type: str, id_token: str = "") -> dict:
    """送出去，回傳 JSON 的內容。對方說不行也照樣回傳，連不上或看不懂才停。"""
    headers = {"Content-Type": content_type, "User-Agent": "ask-vans-submit"}
    if id_token:
        headers["Authorization"] = f"Bearer {id_token}"
    try:
        try:
            response = build_opener(NoRedirect).open(Request(url, content, headers), timeout=REQUEST_SECONDS)
        except HTTPError as error:
            response = error
        with response:
            answer = json.loads(response.read())
    except (OSError, HTTPException, ValueError):
        raise Stop(UNREACHABLE) from None
    if not isinstance(answer, dict) or (response.status >= 500 and "message" not in answer):
        raise Stop(UNREACHABLE)
    return answer


def ask_island(action: str, station: str, content: bytes, id_token: str = "") -> dict:
    url = f"{ISLAND_URL}/api/program/{action}?{urlencode({'station': station})}"
    answer = post(url, content, "application/json", id_token)
    if not isinstance(answer.get("message"), str):
        raise Stop(UNREACHABLE)
    return answer


def explain(answer: dict) -> str:
    """島說的原因，還有交件檔要修的地方。"""
    return "\n".join([answer["message"], *(f"- {problem}" for problem in answer.get("problems") or [])])


class Confirmation(ThreadingHTTPServer):
    """在自己的電腦上等 Router 的回答。「/」轉到 Router，「/oauth/callback」接回答。"""

    daemon_threads = True
    timeout = 0.5  # 每次等多久就回來看時間到了沒

    def __init__(self, nonce: str) -> None:
        super().__init__(("127.0.0.1", 0), ConfirmationHandler)
        self.url = f"http://127.0.0.1:{self.server_port}/"
        self.redirect_uri = f"{self.url}oauth/callback"
        self.state = secrets.token_urlsafe(32)
        self.verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(self.verifier.encode()).digest()).rstrip(b"=")
        self.authorize_url = f"{ROUTER_URL}/oauth/authorize?" + urlencode(
            {
                "response_type": "code",
                "client_id": CLIENT_ID,
                "redirect_uri": self.redirect_uri,
                "scope": "openid student",
                "state": self.state,
                "nonce": nonce,
                "code_challenge": challenge.decode(),
                "code_challenge_method": "S256",
            }
        )
        self.answers: list[str] = []  # Router 給的 code。學生沒有確認成功時是空字串

    def wait_for_code(self, deadline: float) -> str:
        while not self.answers:
            if time.monotonic() > deadline:
                raise Stop(NO_ANSWER)
            self.handle_request()
        if not self.answers[0]:
            raise Stop(NOT_CONFIRMED)
        return self.answers[0]

    def handle_error(self, *args: object) -> None:
        """瀏覽器中途斷線不用告訴學生。"""


class ConfirmationHandler(BaseHTTPRequestHandler):
    server: Confirmation

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path == "/":
            self.send_response(302)
            self.send_header("Location", self.server.authorize_url)
            self.end_headers()
            return
        query = parse_qs(url.query)
        if url.path != "/oauth/callback" or query.get("state") != [self.server.state]:
            self.show("這不是這次交件的網頁。請回到 VS Code。", 404)
            return
        code = query.get("code", [""])[0]
        try:
            self.show(CONFIRMED if code else "沒有確認到你的身分。請回到 VS Code 看說明。")
        finally:
            self.server.answers.append(code)

    def log_message(self, *args: object) -> None:
        """不記錄，因為網址裡有確認身分用的資料。"""

    def show(self, text: str, status: int = 200) -> None:
        page = (
            '<!doctype html><html lang="zh-Hant"><meta charset="utf-8">'
            "<style>body{display:grid;place-content:center;min-height:100vh;margin:0;"
            "font:2rem/1.6 system-ui,sans-serif;text-align:center}p{margin:1em}</style>"
            f"<title>凡思島交件</title><p>{text}</p></html>"
        ).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)


def confirm_identity(nonce: str, deadline: float) -> str:
    """請學生在瀏覽器確認身分，回傳身分證明。"""
    with Confirmation(nonce) as confirmation:
        print(f"請在瀏覽器確認身分。瀏覽器沒有打開，就點這個網址：{confirmation.url}")
        webbrowser.open(confirmation.url)
        code = confirmation.wait_for_code(deadline)
    fields = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": confirmation.redirect_uri,
        "code_verifier": confirmation.verifier,
        "client_id": CLIENT_ID,
    }
    answer = post(f"{ROUTER_URL}/oauth/token", urlencode(fields).encode(), "application/x-www-form-urlencoded")
    if not isinstance(answer.get("id_token"), str):
        raise Stop(NOT_CONFIRMED)
    return answer["id_token"]


def submit(station: str, path: Path) -> str:
    """交一次，回傳島收下以後說的話。"""
    deadline = time.monotonic() + WAIT_SECONDS
    if not ISLAND_URL:
        raise Stop(NOT_OPEN)
    try:
        work = path.read_bytes()
    except OSError:
        raise Stop(NO_FILE.format(path.as_posix())) from None
    fingerprint = json.dumps({"sha256": hashlib.sha256(work).hexdigest()}).encode()
    ready = ask_island("nonce", station, fingerprint)
    if not isinstance(ready.get("nonce"), str):
        raise Stop(explain(ready))
    id_token = confirm_identity(ready["nonce"], deadline)
    answer = ask_island("submissions", station, work, id_token)
    if answer.get("state") != "graded":
        raise Stop(explain(answer))
    return answer["message"]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)  # 等「繼續」的時候，AI 就看得到網址
    parser = argparse.ArgumentParser(description="把交件檔送到凡思島")
    parser.add_argument("station", help="站名，例如 market")
    parser.add_argument("file", type=Path, help="交件檔，例如 線性回歸/交件檔.json")
    arguments = parser.parse_args()
    try:
        print(submit(arguments.station, arguments.file))
    except Stop as stop:
        print(stop)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
