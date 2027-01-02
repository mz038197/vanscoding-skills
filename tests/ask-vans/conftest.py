"""在 repo 的根目錄執行：

uv run --no-project --with pytest pytest tests/ask-vans
"""

import threading
from collections.abc import Iterator
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
from fakes import FakeServer, Student, make_browser


@pytest.fixture
def server() -> Iterator[FakeServer]:
    """假的島和假的 Router，開在同一個埠。"""
    fake = FakeServer()
    thread = threading.Thread(target=fake.serve_forever, kwargs={"poll_interval": 0.05})
    thread.start()
    yield fake
    fake.shutdown()
    thread.join()
    fake.server_close()


@pytest.fixture
def student(server: ThreadingHTTPServer, tmp_path: Path) -> Iterator[Student]:
    """學生的電腦：中文而且有空格的專案資料夾，裡面有交件檔。"""
    project = tmp_path / "我的 專案"
    (project / "線性回歸").mkdir(parents=True)
    (project / "線性回歸/交件檔.json").write_text('{"chosen": 2, "note": "颱風"}', encoding="utf-8")
    someone = Student(project, make_browser(tmp_path), server.url)
    yield someone
    someone.close()
