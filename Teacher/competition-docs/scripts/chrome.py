"""用電腦上的 Chrome 把 HTML 變成 PDF。"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from workspace import Stop

INSTALL = (
    "檢查和產生檔案都要用 Google Chrome。\n"
    "請安裝 Google Chrome（https://www.google.com/chrome/），再執行一次。\n"
    "已經安裝但還是看到這個訊息時，把環境變數 CHROME_PATH 設成 Chrome 執行檔的位置。"
)
TIMEOUT_SECONDS = 120


def find_chrome() -> Path:
    if chosen := os.environ.get("CHROME_PATH"):
        candidates = [chosen]
    else:
        candidates = [
            str(Path(folder) / "Google/Chrome/Application/chrome.exe")
            for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
            if (folder := os.environ.get(name))
        ]
        candidates.append(
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        )
        candidates += [
            path
            for name in ("chrome", "google-chrome", "google-chrome-stable")
            if (path := shutil.which(name))
        ]
    for candidate in candidates:
        if Path(candidate).is_file():
            return Path(candidate)
    raise Stop(f"找不到 Google Chrome。\n{INSTALL}")


def print_pdf(chrome: Path, page: Path, target: Path) -> None:
    # Chrome 關掉以後可能還有一小段時間鎖住設定資料夾，所以刪不掉時不當成錯誤。
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        command = [
            str(chrome),
            "--headless=new",
            "--disable-gpu",
            "--disable-extensions",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={profile}",
            # 頁首和頁尾會印出檔案位置，裡面可能有學生的帳號名稱。
            "--no-pdf-header-footer",
            f"--print-to-pdf={target}",
            page.as_uri(),
        ]
        try:
            subprocess.run(
                command, capture_output=True, check=False, timeout=TIMEOUT_SECONDS
            )
        except subprocess.TimeoutExpired:
            raise Stop("Chrome 太久沒有回應。請再執行一次。") from None
        except OSError:
            raise Stop(f"不能執行 {chrome}。\n{INSTALL}") from None
    if not target.is_file():
        raise Stop("Chrome 沒有產生 PDF。請更新 Google Chrome，再執行一次。")
