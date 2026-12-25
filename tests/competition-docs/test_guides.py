"""引導內容的文字。情況的表格在 VC-597 的留言。"""

import re

import pytest
from helpers import REPO

SKILL = REPO / "Teacher/competition-docs"


def poster_message() -> list[str]:
    """請學生確認「海報」的訊息裡，每一個〈〉的內容。"""
    text = (SKILL / "references/yuxiu-texts.md").read_text("utf-8")
    message = text[text.index("> 這是「海報」的內容") :]
    message = message[: message.index("都對請回「同意」")]
    return re.findall(r"〈(.*)〉", message)


@pytest.mark.parametrize(
    ("start", "shown"),
    [
        ("表格：一句話介紹、問題、做法", ["中文", "英文", "來源"]),
        ("表格：每一個方塊", ["圖示", "中文", "英文", "做什麼", "預計", "來源"]),
        ("一條連線一行", ["→", "Test photo", "預計", "來源"]),
        ("一條連線一行", ["兩種流程", "流程名稱"]),
        ("表格：每一個步驟", ["中文", "英文", "預計", "來源"]),
        (
            "表格：每一個判斷",
            ["中文", "英文", "可以", "不行", "不行時做", "再接到", "預計", "來源"],
        ),
        ("表格：圖片重點", ["哪一張圖", "位置", "中文", "英文", "預計"]),
        ("表格：技術", ["用途", "工具", "英文", "來源"]),
        ("表格：測試結果", ["狀態", "數字", "中文", "英文", "沒成功", "來源"]),
        ("表格：接下來", ["時間", "事", "英文", "來源"]),
    ],
)
def test_student_sees_every_field_of_the_poster(start: str, shown: list[str]) -> None:
    (part,) = [part for part in poster_message() if part.startswith(start)]

    assert [word for word in shown if word not in part] == []


@pytest.mark.parametrize(
    "words",
    [
        "再請學生確認 `海報`",
        "先問學生可以少哪一個",
        "改了作品名稱時，照 yuxiu-texts.md 的「學生後來改了答案」",
        "換了截圖時，照 yuxiu-pictures.md",
    ],
)
def test_step_8_says_what_to_confirm_again(words: str) -> None:
    text = (SKILL / "SKILL.md").read_text("utf-8")
    (row,) = [line for line in text.splitlines() if "哪一區放不下" in line]

    assert words in row


def test_new_poster_picture_asks_for_the_places_again() -> None:
    text = (SKILL / "references/yuxiu-pictures.md").read_text("utf-8")
    (line,) = [line for line in text.splitlines() if line.startswith("換過圖片以後")]

    for words in ("換的是海報畫面", "`grid`", "位置", "`海報.md`", "再確認 `海報`"):
        assert words in line


def test_new_picture_asks_for_the_caption_and_the_mock_mark_again() -> None:
    text = (SKILL / "references/yuxiu-pictures.md").read_text("utf-8")
    (line,) = [line for line in text.splitlines() if line.startswith("換過圖片以後")]

    for words in ("「說明」", "「示意圖」", "真的截圖", "再確認 `圖片說明`"):
        assert words in line


def test_student_points_at_cells_and_sees_the_frame() -> None:
    text = (SKILL / "references/yuxiu-pictures.md").read_text("utf-8")
    text = text[text.index("### 海報畫面1、海報畫面2") : text.index("## 確認說明文字")]

    # 先做格子圖，再問，寫好以後再做一次，讓學生看紅框。
    order = [
        "執行 `grid 育秀盃`",
        "從哪一格到哪一格",
        "寫進 `海報.md`",
        "再執行一次 `grid 育秀盃`",
        "紅框",
        "有沒有框到別的東西",
    ]
    places = [text.find(words) for words in order]
    assert -1 not in places and places == sorted(places)
    assert "左上" not in text


@pytest.mark.parametrize("file", ["SKILL.md", "references/folder-format.md"])
def test_guide_says_what_to_do_in_a_sandbox(file: str) -> None:
    text = (SKILL / file).read_text("utf-8")
    (line,) = [line for line in text.splitlines() if "沙箱" in line]

    assert "在沙箱外面再執行一次同一個指令" in line
    assert "結束碼 2" in line or line.startswith("| 2 |")


def test_every_sentence_comes_from_an_answer_of_the_student() -> None:
    text = (SKILL / "references/yuxiu-texts.md").read_text("utf-8")
    write, check = (
        text[text.index(start) : text.index(end)]
        for start, end in (
            ("## 每一段怎麼做", "## 學生不知道的內容"),
            ("## 給學生看以前", "## 順序和大綱"),
        )
    )

    # 字數不夠時問學生，不加字。學生看得到每一句從哪裡來。
    assert "接近字數的上限" not in text
    assert "字數不夠時問學生" in write
    assert "每一句從哪裡來：" in write
    # 找不到原話的句子：刪掉，或先問、先存進共用答案，再寫。
    (rule,) = [line for line in check.splitlines() if "指得出" in line]
    for words in ("每一句", "`共用答案.md`", "刪掉", "先問學生", "再寫"):
        assert words in rule
    assert "英文只翻譯中文" in check


def test_readme_backup_sentence_finds_the_skill() -> None:
    text = (REPO / "README.md").read_text("utf-8")

    assert text.count("「讀 .agents/skills/competition-docs/SKILL.md，") == 2
    assert "專案裡沒有 `.agents/skills/competition-docs` 時" in text
    assert "If the project has no `.agents/skills/competition-docs`" in text
    assert "把 `.agents` 換成 `.claude`" in text
    assert "change `.agents` to `.claude`" in text
    assert "範圍時選 **Project**" in text and "Select **Project**" in text
