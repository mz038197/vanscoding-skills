"""學生看過每張圖片的確認，以及最後的清單。"""

from pathlib import Path

import pytest
from helpers import (
    YUXIU,
    assert_draft,
    confirm,
    draw_picture,
    edit,
    outputs,
    run,
    write_confirmed,
)

CHECKLIST = f"{YUXIU}/最後的清單.md"
MISSING, NEXT, DATES = ("## 還缺什麼", "## 作品接下來要做什麼", "## 之後的日期")


def checklist(project: Path) -> dict[str, str]:
    """清單的開頭和三個部分。"""
    text = (project / CHECKLIST).read_text("utf-8")
    start, rest = text.split(MISSING)
    missing, rest = rest.split(NEXT)
    todo, dates = rest.split(DATES)
    return {"開頭": start, "還缺": missing, "接下來": todo, "日期": dates}


def test_pictures_must_be_seen_again_after_they_change(complete_project: Path) -> None:
    picture = complete_project / "比賽文件/圖片/拍照畫面.png"
    draw_picture(picture, (900, 1600), "#123456")

    assert_draft(
        complete_project,
        "[圖片說明.md] 畫面1：確認以後又換過圖片",
        "--confirm 看過畫面1",
        "有 1 件事要改",
    )
    assert "畫面1：確認以後又換過圖片" in checklist(complete_project)["還缺"]

    result = run(complete_project, "check", "育秀盃", "--confirm", "看過畫面1")
    assert result.returncode == 0
    assert "拍照畫面.png" in result.stdout
    assert run(complete_project, "check", "育秀盃").returncode == 0


@pytest.mark.parametrize("was_seen", [True, False])
@pytest.mark.parametrize(
    ("title", "file", "look"),
    [
        ("畫面1", "拍照畫面", "也看「說明」和「示意圖」還對不對"),
        ("作品圖1", "作品圖一", "也看「說明」和「示意圖」還對不對"),
        (
            "海報畫面1",
            "海報拍照",
            "也看「示意圖」還對不對，再用 grid 看「海報.md」的重點",
        ),
    ],
)
def test_a_changed_picture_needs_its_details_again(
    complete_project: Path, title: str, file: str, look: str, was_seen: bool
) -> None:
    if not was_seen:
        (complete_project / "比賽文件/確認紀錄.json").unlink()
    draw_picture(complete_project / f"比賽文件/圖片/{file}.png", (900, 1600), "#123456")

    lines = run(complete_project, "check", "育秀盃").stdout.splitlines()

    what = "確認以後又換過圖片" if was_seen else "學生還沒確認看過這張圖片"
    (place,) = [i for i, line in enumerate(lines) if f"] {title}：{what}" in line]
    assert look in "".join(lines[place : place + 2])


def test_another_file_for_the_same_place_must_be_seen(complete_project: Path) -> None:
    draw_picture(complete_project / "比賽文件/圖片/新畫面.png", (900, 1600), "#123456")
    edit(complete_project, "圖片說明.md", "拍照畫面.png", "新畫面.png")
    confirm(complete_project, "圖片說明")

    assert_draft(complete_project, "畫面1：確認以後又換過圖片")


def test_text_confirmation_does_not_confirm_pictures(complete_project: Path) -> None:
    (complete_project / "比賽文件/確認紀錄.json").unlink()
    confirm(complete_project, "圖片說明")

    result = run(complete_project, "check", "育秀盃")

    for title in (
        *("畫面1", "畫面2", "作品圖1", "作品圖2"),
        *("海報畫面1", "海報畫面2"),
    ):
        assert f"{title}：學生還沒確認看過這張圖片" in result.stdout


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("看過畫面3", "畫面3：還沒填「檔案」"),
        ("看過作品圖2", "作品圖2：找不到圖片「作品圖二.png」"),
    ],
)
def test_a_picture_that_is_not_there_cannot_be_confirmed(
    complete_project: Path, name: str, message: str
) -> None:
    (complete_project / "比賽文件/圖片/作品圖二.png").unlink()

    result = run(complete_project, "check", "育秀盃", "--confirm", name)

    assert result.returncode == 1
    assert "沒有記錄任何確認" in result.stdout
    assert message in result.stdout


def test_checklist_of_a_complete_work(complete_project: Path) -> None:
    run(complete_project, "check", "育秀盃")
    assert not (complete_project / CHECKLIST).exists()

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout
    assert "最後的清單.md" in result.stdout
    parts = checklist(complete_project)
    assert "檢查全部通過" in parts["開頭"]
    assert "草稿" not in parts["開頭"]
    assert "主題" not in parts["還缺"]
    for item in ("語音找書：複賽前完成", "匯入整個館藏", "畫面2", "作品圖1", "試用"):
        assert item in parts["接下來"]
    assert "作品圖2" not in parts["接下來"]
    for date, what in (
        ("2026-12-31 23:59", "初賽截止"),
        ("2027-02-16 23:59", "1 分鐘內的作品影片"),
        ("2027 年 4 月", "現場操作"),
    ):
        line = next(line for line in parts["日期"].splitlines() if date in line)
        assert what in line
    assert "截止前可以重新上傳" in parts["日期"]


def test_checklist_of_a_draft_lists_every_problem(complete_project: Path) -> None:
    edit(complete_project, "基本資料.md", "競賽編號：YS24-0099", "競賽編號：")
    (complete_project / "比賽文件/名字檔.txt").unlink()

    assert_draft(complete_project)

    parts = checklist(complete_project)
    assert "草稿" in parts["開頭"]
    for message in ("還沒填「競賽編號」", "[名字檔.txt] 找不到這個檔案", "要改："):
        assert message in parts["還缺"]


def test_checklist_before_anything_is_written(tmp_path: Path) -> None:
    run(tmp_path, "init", "育秀盃")

    assert run(tmp_path, "make", "育秀盃").returncode == 1

    parts = checklist(tmp_path)
    assert parts["還缺"].count("[作品狀況.md]") == 2
    assert "在「作品狀況.md」寫下還沒做好的功能" in parts["接下來"]


def test_theme_that_may_not_fit_is_not_a_draft(complete_project: Path) -> None:
    edit(complete_project, "作品狀況.md", "符合", "可能不符")

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout
    assert "主題可能不符" in result.stdout
    assert not any(name.startswith("草稿") for name in outputs(complete_project))
    parts = checklist(complete_project)
    assert "檢查全部通過" in parts["開頭"]
    assert "主題可能不符" in parts["還缺"]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (None, "找不到這個檔案"),
        (b"", "還沒寫主題"),
        ("## 主題\n符合".encode(), "還沒寫預計的功能"),
        ("## 主題\n不知道\n\n## 預計的功能\n- 匯入".encode(), "主題不能是「不知道」"),
        (
            "## 主題\n符合\n\n## 預計的功能\n無".encode(),
            "這裡沒有預計的功能，但是「功能介紹」寫了「預計」",
        ),
        ("## 主題\n符合\n\n## 計畫\n- 匯入".encode(), "不認得標題「計畫」"),
        ("## 主題\n符合".encode("cp950"), "這個檔案不是 UTF-8"),
    ],
)
def test_status_file_problems_are_only_reminders(
    complete_project: Path, content: bytes | None, message: str
) -> None:
    path = complete_project / YUXIU / "作品狀況.md"
    if content is None:
        path.unlink()
    else:
        path.write_bytes(content)

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout
    assert f"[作品狀況.md] {message}" in result.stdout
    assert message in checklist(complete_project)["還缺"]


def test_nothing_planned(complete_project: Path) -> None:
    (complete_project / YUXIU / "作品狀況.md").write_text(
        "## 主題\n**符合**\n\n## 預計的功能\n無\n", "utf-8"
    )
    write_confirmed(complete_project, "功能介紹", "字" * 400)

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout
    assert "提醒" not in result.stdout
    assert "語音找書" not in checklist(complete_project)["接下來"]
