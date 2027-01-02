"""學生說「幫我交」以後，submit.py 做的事。"""

from urllib.parse import urlencode

import pytest
from fakes import CODE, GRADED, ID_TOKEN, NONCE, FakeServer, Student, visit, wait_for

UNREACHABLE = "暫時連不上。請等一下再交一次，或自己到島上上傳。"
NOT_CONFIRMED = "這次沒有確認到你的身分，所以沒有交出去。請再交一次，或自己到島上上傳。"
NONCE_PATH = "/api/program/nonce"
SUBMISSIONS_PATH = "/api/program/submissions"


def test_one_continue_hands_in_the_same_bytes_and_prints_the_island_message(server: FakeServer, student: Student) -> None:
    student.start()

    page = student.press_continue()

    assert student.finish() == 0
    assert "身分確認好了，請回到 VS Code 看結果。這一頁可以關掉。" in page
    assert server.submitted == (student.project / "線性回歸/交件檔.json").read_bytes()
    assert GRADED["message"] in student.output
    assert "已經說過" not in student.output


def test_opens_the_browser_at_the_printed_address(student: Student) -> None:
    student.start()

    assert student.local_url() == wait_for(student.opened)


def test_never_prints_or_stores_the_identity(server: FakeServer, student: Student) -> None:
    before = sorted(student.project.rglob("*"))
    student.start()
    student.press_continue()
    student.finish()

    assert not [secret for secret in (NONCE, CODE, ID_TOKEN, server.authorization["state"]) if secret in student.output]
    assert sorted(student.project.rglob("*")) == before


def test_missing_file_says_to_make_it_first(server: FakeServer, student: Student) -> None:
    (student.project / "線性回歸/交件檔.json").unlink()
    student.start()

    assert student.finish() == 1
    assert student.output.strip() == "找不到 `線性回歸/交件檔.json`。請先在實驗本產生交件檔，再交一次。"
    assert server.requests == []


def test_island_without_an_address_is_not_open_yet(student: Student) -> None:
    del student.env["VANS_ISLAND_URL"]
    student.start()

    assert student.finish() == 1
    assert student.output.strip() == "島還沒開放。"


def test_says_what_to_do_when_nobody_presses_continue(server: FakeServer, student: Student) -> None:
    student.start(wait_seconds=0.5)

    assert student.finish() == 1
    assert "沒有等到你按「繼續」" in student.output
    assert "網頁說課堂已結束，或沒有課堂可以繼續，就下次上課再補交" in student.output
    assert "自己到島上上傳" in student.output
    assert SUBMISSIONS_PATH not in server.requests


def test_ignores_an_answer_with_another_state(server: FakeServer, student: Student) -> None:
    student.start()
    url = student.local_url()

    page = visit(f"{url}oauth/callback?{urlencode({'code': 'someone-else', 'state': 'wrong'})}")
    visit(f"{url}favicon.ico")
    visit(url)

    assert "身分確認好了" not in page
    assert student.finish() == 0
    assert GRADED["message"] in student.output


def test_router_answers_with_an_error(server: FakeServer, student: Student) -> None:
    server.authorize_error = "access_denied"
    student.start()

    page = student.press_continue()

    assert student.finish() == 1
    assert "身分確認好了" not in page
    assert student.output.endswith(NOT_CONFIRMED + "\n")


def test_router_gives_no_identity(server: FakeServer, student: Student) -> None:
    server.token_reply = (400, {"error": "invalid_grant"})
    student.start()
    student.press_continue()

    assert student.finish() == 1
    assert student.output.endswith(NOT_CONFIRMED + "\n")
    assert SUBMISSIONS_PATH not in server.requests


def test_island_refusal_is_printed_once_and_not_retried(server: FakeServer, student: Student) -> None:
    message = "還沒接受委託。請先回島上找菜市場老闆接委託，再交一次。"
    server.submission_reply = (403, {"state": "refused", "reason": "assignment_not_accepted", "message": message})
    student.start()
    student.press_continue()

    assert student.finish() == 1
    assert student.output.endswith(message + "\n")
    assert server.requests.count(SUBMISSIONS_PATH) == 1


def test_lists_the_problems_of_a_file_that_cannot_be_graded(server: FakeServer, student: Student) -> None:
    message = "這個檔案還不能評分，原本的成績不變。請照列出的問題改好，再交一次。"
    server.submission_reply = (422, {"state": "ungradable", "message": message, "problems": ["第 5 題沒有答案", "沒有發現"]})
    student.start()
    student.press_continue()

    assert student.finish() == 1
    assert student.output.endswith(f"{message}\n- 第 5 題沒有答案\n- 沒有發現\n")


def test_island_refuses_before_the_browser_opens(server: FakeServer, student: Student) -> None:
    server.nonce_reply = (501, {"state": "not_ready", "message": "這一站還沒有交件功能，不能交。請問老師。"})
    student.start()

    assert student.finish() == 1
    assert student.output == "這一站還沒有交件功能，不能交。請問老師。\n"
    assert not student.opened.exists()


@pytest.mark.parametrize(
    "answer",
    [(404, b"not found"), (502, b"<html>"), (200, []), (200, {"state": "ready"}), (302, b"")],
    ids=["text", "html", "not-an-object", "no-message", "redirect"],
)
def test_unreadable_island_answer_counts_as_unreachable(server: FakeServer, student: Student, answer: tuple[int, object]) -> None:
    server.nonce_reply = answer
    student.start()

    assert student.finish() == 1
    assert student.output == UNREACHABLE + "\n"


def test_no_connection_to_the_island(student: Student) -> None:
    student.env["VANS_ISLAND_URL"] = "http://127.0.0.1:9"
    student.start()

    assert student.finish() == 1
    assert student.output == UNREACHABLE + "\n"


@pytest.mark.parametrize("answer", [b"down", {"detail": "unavailable"}], ids=["text", "json"])
def test_router_goes_down_after_continue(server: FakeServer, student: Student, answer: object) -> None:
    server.token_reply = (503, answer)
    student.start()
    student.press_continue()

    assert student.finish() == 1
    assert student.output.endswith(UNREACHABLE + "\n")
