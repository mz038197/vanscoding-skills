"""文件裡不能出現名字檔的名字，訊息和小程式寫的檔案也不能印出名字。名字都是虛構的。"""

import json
import re
from pathlib import Path

import pymupdf
import pytest
from helpers import OUTPUT, YUXIU, assert_draft, edit, outputs, run, write_confirmed

NAMES_FILE = "比賽文件/名字檔.txt"
HIDDEN = "（名字）"


def add_names(project: Path, *names: str) -> None:
    path = project / NAMES_FILE
    path.write_text(path.read_text("utf-8") + "\n".join(names) + "\n", "utf-8")


def everything_written(project: Path) -> str:
    """小程式寫的檔案的檔名和文字，去掉空白。"""
    parts = []
    for path in (project / OUTPUT).iterdir():
        parts.append(path.name)
        if path.suffix == ".pdf":
            with pymupdf.open(path) as pdf:
                parts += [json.dumps(pdf.metadata, ensure_ascii=False)]
                parts += [page.get_text() for page in pdf]
        elif path.suffix == ".txt":
            parts.append(path.read_text("utf-8"))
    for name in (
        "比賽文件/產生紀錄.json",
        "比賽文件/確認紀錄.json",
        f"{YUXIU}/最後的清單.md",
    ):
        parts.append((project / name).read_text("utf-8"))
    return re.sub(r"\s", "", "".join(parts))


@pytest.mark.parametrize(
    "written",
    [
        "海風高中",
        "海 風　高\n中",
        "海**風高**中",
        "海\u200b風高中",
        "sbhs",
        "ＳＢＨＳ",
        "S B H S",
        "S.B.H.S.",
        "Seabreeze  high\nschool",
        "SeabreezeHighSchool",
        "臺東海風高中的",
        "ian-moss",
        "Ian_Moss",
        "海風(高中)",
        "海風（高中）",
        "「海風」高中",
        '海"風高中',
        "SBHSs",
        "SBHSStudent",
        "TheSBHS",
    ],
)
def test_simple_variations_of_a_name_are_found(
    complete_project: Path, written: str
) -> None:
    write_confirmed(
        complete_project, "其它競賽", f"沒有參加。\n\n我們是 {written} 的隊伍"
    )

    result = run(complete_project, "check", "育秀盃")

    assert result.returncode == 1
    assert "[文字/其它競賽.md] 第 2 段有名字檔裡的名字" in result.stdout
    assert "檢查沒有通過，有 1 件事要改" in result.stdout
    assert written not in result.stdout


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("NTU", "在 century 這個字裡，in turn 也不算"),
        ("Ina", "we put it in a library，中文"),
        ("Ian", "Brian 是別的字，中文"),
        ("101", "一共有 2101 本書"),
        ("NTU", "CENTURY 和 NTUC 是別的字"),
        ("海風高中", "窗外有海風。高中生在看書"),
    ],
)
def test_a_name_inside_another_english_word_is_not_a_name(
    complete_project: Path, name: str, text: str
) -> None:
    add_names(complete_project, name)
    write_confirmed(complete_project, "其它競賽", "中文的說明文字：" + text)

    result = run(complete_project, "check", "育秀盃")

    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    "text", ["資訊科技", "資訊科技優班", "資訊科（技高）", "資訊科學生"]
)
def test_a_department_is_found_also_in_an_ordinary_word(
    complete_project: Path, text: str
) -> None:
    add_names(complete_project, "資訊科")
    write_confirmed(complete_project, "其它競賽", f"我們是{text}")

    result = run(complete_project, "check", "育秀盃")

    assert result.returncode == 1
    assert "[文字/其它競賽.md] 第 1 段有名字檔裡的名字" in result.stdout
    assert "一般的詞剛好包含名字，也換一個說法" in result.stdout
    assert "資訊科" not in result.stdout


def test_a_different_form_of_tai_and_accents_are_found(complete_project: Path) -> None:
    add_names(complete_project, "台東海角國中", "José Peña")
    write_confirmed(
        complete_project, "其它競賽", "臺東海角國中的比賽\n\nJose\u0301 Pena 的比賽"
    )

    result = run(complete_project, "check", "育秀盃")

    assert "第 1 段有名字檔裡的名字" in result.stdout
    assert "第 2 段有名字檔裡的名字" in result.stdout


def test_every_text_is_checked_and_no_name_is_printed(complete_project: Path) -> None:
    edit(complete_project, "基本資料.md", "YS24-0099", "sbhs-24")
    edit(complete_project, "基本資料.md", "雲朵實驗隊", "林小樹和朋友")
    edit(complete_project, "圖片說明.md", "三個主要畫面", "林小樹畫的畫面")
    edit(complete_project, "海報.md", "用手機拍下書背", "林小樹拍下書背")
    edit(complete_project, "海報.md", "See the shelf", "Ian Moss walks")
    for name in ("作品名稱_中文", "作品說明_中文", "作品動機", "執行計劃"):
        path = complete_project / YUXIU / f"文字/{name}.md"
        path.write_text("林小樹" + path.read_text("utf-8"), "utf-8")
    edit(
        complete_project, "文字/作品說明_英文.md", "a volunteer takes", "Ian Moss takes"
    )
    edit(complete_project, "文字/作品名稱_英文.md", "Library", "SBHS")
    edit(complete_project, "作品狀況.md", "語音找書", "林小樹做語音找書")
    confirmed = run(
        complete_project,
        *("check", "育秀盃", "--confirm", "圖片說明", "海報", "作品名稱_中文"),
        *("作品名稱_英文", "作品說明_中文", "作品說明_英文", "作品動機", "執行計劃"),
    )
    assert "[海報.md] 步驟1（中文）：有名字檔裡的名字" in confirmed.stdout

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 1
    for place in (
        "[基本資料.md] 競賽編號：",
        "[基本資料.md] 隊伍名稱：",
        "[圖片說明.md] 作品圖2：說明",
        "[海報.md] 步驟1（中文）：",
        "[海報.md] 步驟3（英文）：",
        "[文字/作品名稱_中文.md] 第 1 段",
        "[文字/作品名稱_英文.md] 第 1 段",
        "[文字/作品說明_中文.md] 第 1 段",
        "[文字/作品說明_英文.md] 第 2 段",
        "[文字/作品動機.md] 第 1 段",
        "[文字/執行計劃.md] 第 1 段",
    ):
        assert f"{place}有名字檔裡的名字" in result.stdout
    # 有名字的競賽編號不會變成檔名。
    assert "草稿_企劃書.pdf" in outputs(complete_project)
    written = everything_written(complete_project)
    assert HIDDEN in confirmed.stdout and HIDDEN in written
    for text in (confirmed.stdout, result.stdout, written):
        for name in ("林小樹", "sbhs", "ianmoss"):
            assert name not in re.sub(r"\s", "", text).casefold()


def test_messages_that_quote_the_student_hide_names(complete_project: Path) -> None:
    edit(complete_project, "基本資料.md", "競賽編號：YS24-0099", "競賽編號：林小樹1")
    edit(complete_project, "基本資料.md", "舊作聲明：未使用", "舊作聲明：林小樹2")
    edit(complete_project, "基本資料.md", "配色：晴空", "配色：林小樹3\n林小樹4")
    edit(complete_project, "海報.md", "## 接下來2", "## 林 小樹5")
    edit(complete_project, "圖片說明.md", "海報拍照.png", "林小樹6.png")
    edit(complete_project, "圖片說明.md", "地圖畫面.png", "林小樹7.png")
    edit(complete_project, "圖片說明.md", "示意圖：否", "示意圖：林小樹8")
    (complete_project / "比賽文件/圖片/林小樹7.png").write_text("不是圖片", "utf-8")

    checked = run(complete_project, "check", "育秀盃")
    refused = run(complete_project, "check", "育秀盃", "--confirm", "林小樹9")

    assert refused.returncode == 2
    text = checked.stdout + refused.stderr
    assert "林小樹" not in text and "林 小樹" not in text
    for number in range(1, 10):
        assert f"{HIDDEN}{number}" in text


def test_a_name_in_two_equal_places_is_not_printed(complete_project: Path) -> None:
    edit(
        complete_project,
        "海報.md",
        "位置：C5 到 H8\n中文：書名和索書號",
        "位置：林小樹旁邊\n中文：書名和索書號",
    )
    edit(
        complete_project,
        "海報.md",
        "## 海報畫面2重點1",
        "## 海報畫面1重點2\n位置：林小樹旁邊\n中文：書名\n英文：Title\n預計：否\n\n## 海報畫面2重點1",
    )

    checked = run(complete_project, "check", "育秀盃")

    assert "海報畫面1重點2：位置不能是" in checked.stdout
    assert "林小樹" not in checked.stdout


def test_a_project_folder_with_a_name_is_not_printed(complete_project: Path) -> None:
    folder = complete_project.with_name("林小樹的專案")
    complete_project.rename(folder)

    texts = [run(folder, command, "育秀盃").stdout for command in ("init", "make")]
    (folder / YUXIU / "圖片說明.md").unlink()
    (folder / YUXIU / "圖片說明.md").mkdir()  # 讀不了的檔案
    texts.append(run(folder, "check", "育秀盃").stderr)
    (folder / YUXIU).rename(folder / "比賽文件/別的比賽")
    texts.append(run(folder, "check", "育秀盃").stderr)

    for text in texts:
        assert text and "林小樹" not in text


def test_init_makes_an_empty_names_file(tmp_path: Path) -> None:
    result = run(tmp_path, "init", "育秀盃")

    assert "名字檔.txt" in result.stdout
    text = (tmp_path / NAMES_FILE).read_text("utf-8")
    assert all(
        line.startswith("<!--") and line.endswith("-->")
        for line in text.split("\n")
        if line
    )
    assert "[名字檔.txt] 還沒有名字" in run(tmp_path, "check", "育秀盃").stdout

    (tmp_path / NAMES_FILE).write_text("林小樹\n", "utf-8")
    assert run(tmp_path, "init", "育秀盃").returncode == 0
    assert (tmp_path / NAMES_FILE).read_text("utf-8") == "林小樹\n"


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (None, "找不到這個檔案"),
        (b"", "還沒有名字"),
        ("<!-- 林小樹 -->\n\n".encode(), "還沒有名字"),
        ("林小樹".encode("cp950"), "這個檔案不是 UTF-8"),
        ("林小樹".encode("utf-16"), "這個檔案不是 UTF-8"),
        ("海風高中\n樹".encode(), "第 2 行只有 1 個字"),
        ("海風高中\n***".encode(), "第 2 行沒有名字"),
        ("老師\n林小樹".encode(), "第 1 行沒有名字"),
        ("老師：林小樹".encode(), "第 1 行不只一個名字"),
        ("海風高中 林小樹".encode(), "第 1 行不只一個名字"),
        ("林小樹、海風高中".encode(), "第 1 行不只一個名字"),
    ],
)
def test_names_file_that_cannot_be_used_makes_a_draft(
    complete_project: Path, content: bytes | None, message: str
) -> None:
    path = complete_project / NAMES_FILE
    if content is None:
        path.unlink()
    else:
        path.write_bytes(content)

    assert_draft(complete_project, f"[名字檔.txt] {message}")
    result = run(complete_project, "check", "育秀盃")
    assert "檢查沒有通過，有 1 件事要改" in result.stdout
    assert "林小樹" not in result.stdout


def test_labels_and_numbers_in_the_names_file(complete_project: Path) -> None:
    (complete_project / NAMES_FILE).write_text("1. 海風高中\n- 林 小樹\n", "utf-8-sig")
    assert run(complete_project, "check", "育秀盃").returncode == 0

    write_confirmed(complete_project, "其它競賽", "海風高中的比賽\n\n林小樹參加過比賽")
    result = run(complete_project, "check", "育秀盃")
    assert "第 1 段有名字檔裡的名字" in result.stdout
    assert "第 2 段有名字檔裡的名字" in result.stdout


def test_nothing_is_quoted_when_the_names_file_cannot_be_read(
    complete_project: Path,
) -> None:
    (complete_project / NAMES_FILE).write_bytes("林小樹".encode("cp950"))
    edit(complete_project, "基本資料.md", "配色：晴空", "配色：林小樹")
    edit(complete_project, "文字/其它競賽.md", "無", "林小樹參加過")
    # 連線和判斷的訊息也會引用部分的名稱。
    edit(complete_project, "海報.md", "中文：館藏清單", "中文：林小樹清單")
    edit(complete_project, "海報.md", "到：館藏清單", "到：林小樹")
    edit(complete_project, "海報.md", "接在：步驟2", "接在：林小樹")

    checked = run(complete_project, "check", "育秀盃")
    confirmed = run(complete_project, "check", "育秀盃", "--confirm", "其它競賽")

    assert "配色不能是" in checked.stdout
    assert confirmed.returncode == 0
    assert "林小樹" not in checked.stdout + confirmed.stdout
