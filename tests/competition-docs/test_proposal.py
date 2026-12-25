"""育秀盃的企劃書 PDF、作品說明和檢查。"""

import os
import re
import subprocess
from pathlib import Path

import pymupdf
import pytest
from helpers import (
    OUTPUT,
    YUXIU,
    assert_draft,
    confirm,
    draw_picture,
    edit,
    outputs,
    run,
    write_confirmed,
)
from PIL import Image

CHAPTERS = [
    "作品說明介紹",
    "作品動機",
    "執行計劃（使用 AI 工具、執行方法）",
    "功能介紹、系統架構、操作介面、規格說明",
    "預期結果、用途、影響、效益",
    "作品圖",
    "參與其它競賽、修改舊作說明",
]


def pdf_text(path: Path) -> str:
    """PDF 的文字，去掉換行和空白，才不會受到斷行影響。"""
    with pymupdf.open(path) as pdf:
        return re.sub(r"\s", "", "".join(page.get_text() for page in pdf))


def architecture_area(pdf: pymupdf.Document) -> tuple[int, pymupdf.Rect]:
    """架構圖在第幾頁和它的範圍：圖說上面，用線和方塊畫的那一塊。"""
    for page in pdf:
        if captions := page.search_for("系統架構圖（"):
            area = pymupdf.Rect()
            for drawing in page.get_drawings():
                rect = drawing["rect"]
                # 章節標題左邊的色條很窄，不是架構圖。
                if rect.y1 <= captions[0].y0 + 2 and rect.width > 20:
                    area |= rect
            return page.number, area
    raise AssertionError("企劃書裡沒有架構圖")


def test_complete_work_becomes_a_proposal(complete_project: Path) -> None:
    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout + result.stderr
    assert outputs(complete_project) == {
        "YS24-0099_企劃書.pdf",
        "YS24-0099_作品名稱和說明.txt",
        "YS24-0099_海報.jpg",
        "YS24-0099_圖片1.jpg",
        "YS24-0099_圖片2.jpg",
    }
    path = complete_project / OUTPUT / "YS24-0099_企劃書.pdf"
    assert path.stat().st_size < 5_000_000
    with pymupdf.open(path) as pdf:
        assert len(pdf) <= 10
        assert not pdf.metadata["author"]
        for page in pdf:
            assert page.rect.width == pytest.approx(595.3, abs=1)
            assert page.rect.height == pytest.approx(841.9, abs=1)
        spans = [
            span | {"page": page.number}
            for page in pdf
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
            if span["text"].strip()
        ]
        pictures = {image[0] for page in pdf for image in page.get_images()}
        page_number, drawing = architecture_area(pdf)
    body = [span for span in spans if "看懂索書號" in span["text"]]
    assert body and body[0]["size"] == pytest.approx(12, abs=0.1)
    # 主辦規定 12 級字。只有小程式畫的架構圖裡，字可以小到 9pt。
    outside, inside = [], []
    for span in spans:
        is_inside = span["page"] == page_number and drawing.contains(span["origin"])
        (inside if is_inside else outside).append(span["size"])
    assert min(outside) == pytest.approx(12, abs=0.1)
    assert inside and min(inside) >= 8.9
    assert len(pictures) == 4

    text = pdf_text(path)
    positions = [text.index(re.sub(r"\s", "", chapter)) for chapter in CHAPTERS]
    assert positions == sorted(positions)
    head = text[: positions[0]]
    for value in ("YS24-0099", "雲朵實驗隊", "圖書小幫手", "LibraryBuddy"):
        assert value in head
    assert "**" not in text and "#" not in text


def test_text_file_for_the_website(complete_project: Path) -> None:
    run(complete_project, "make", "育秀盃")

    text = (complete_project / OUTPUT / "YS24-0099_作品名稱和說明.txt").read_text(
        "utf-8"
    )
    parts = ["圖書小幫手", "Library Buddy", "每到下課", "During every break"]
    positions = [text.index(part) for part in parts]
    assert positions == sorted(positions)
    assert "雲朵實驗隊" not in text


def test_check_passes_without_writing_files(complete_project: Path) -> None:
    result = run(complete_project, "check", "育秀盃")

    assert result.returncode == 0, result.stdout + result.stderr
    assert "通過" in result.stdout
    assert outputs(complete_project) == set()


def test_mock_pictures_are_marked(complete_project: Path) -> None:
    run(complete_project, "make", "育秀盃")

    # 完整的例子裡，畫面2 是示意圖。作品圖1 也是，但是標記在圖片裡，不是文字。
    text = pdf_text(complete_project / OUTPUT / "YS24-0099_企劃書.pdf")
    assert text.count("示意圖") == 1


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("競賽編號：YS24-0099", "競賽編號：", "競賽編號"),
        ("競賽編號：YS24-0099", "競賽編號：還沒拿到", "競賽編號"),
        ("隊伍名稱：雲朵實驗隊", "隊伍名稱：", "隊伍名稱"),
        ("舊作聲明：未使用", "舊作聲明：", "舊作聲明"),
        ("舊作聲明：未使用", "舊作聲明：不知道", "舊作聲明"),
        ("舊作聲明：未使用", "舊作聲明：採用", "其它競賽"),
        ("舊作聲明：未使用", "舊作聲名：未使用", "看不懂這一行「舊作聲名：未使用」"),
        ("隊伍名稱：雲朵實驗隊", "隊伍名稱：還沒取名", "隊伍名稱不能是「還沒取名」"),
        ("隊伍名稱：雲朵實驗隊", "隊伍名稱：（待定）", "隊伍名稱不能是「(待定)」"),
        ("隊伍名稱：雲朵實驗隊", "隊伍名稱：？？？", "隊伍名稱不能是「???」"),
        ("隊伍名稱：雲朵實驗隊", "隊伍名稱：**雲朵實驗隊", "看不懂這一行"),
        ("隊伍名稱：雲朵實驗隊", "隊伍名稱：***雲朵實驗隊***", "看不懂這一行"),
    ],
)
def test_student_information(
    complete_project: Path, old: str, new: str, message: str
) -> None:
    edit(complete_project, "基本資料.md", old, new)

    assert_draft(complete_project, message)


def test_empty_chapter(complete_project: Path) -> None:
    (complete_project / YUXIU / "文字/作品動機.md").write_text(
        "<!-- 作品動機，200～300 字 -->\n", "utf-8"
    )

    assert_draft(complete_project, "[文字/作品動機.md] 還沒有內容")


def test_missing_text_file(complete_project: Path) -> None:
    (complete_project / YUXIU / "文字/預期結果.md").unlink()

    assert_draft(complete_project, "[文字/預期結果.md] 找不到這個檔案")


def test_text_that_changed_after_confirmation(complete_project: Path) -> None:
    edit(complete_project, "文字/作品動機.md", "八十多本", "九十多本")

    assert_draft(
        complete_project, "[文字/作品動機.md] 確認以後又改過", "--confirm 作品動機"
    )
    # 沒有確認的文字不會放進文件。
    pdf = next((complete_project / OUTPUT).glob("*企劃書.pdf"))
    assert "九十多本" not in pdf_text(pdf)

    confirm(complete_project, "作品動機")
    assert run(complete_project, "make", "育秀盃").returncode == 0
    assert outputs(complete_project) == {
        "YS24-0099_企劃書.pdf",
        "YS24-0099_作品名稱和說明.txt",
        "YS24-0099_海報.jpg",
        "YS24-0099_圖片1.jpg",
        "YS24-0099_圖片2.jpg",
    }


def test_text_that_was_never_confirmed(complete_project: Path) -> None:
    (complete_project / "比賽文件/確認紀錄.json").unlink()

    assert_draft(
        complete_project,
        "[文字/作品名稱_中文.md] 學生還沒確認",
        "[圖片說明.md] 學生還沒確認",
    )


def test_comments_and_line_endings_do_not_undo_confirmation(
    complete_project: Path,
) -> None:
    path = complete_project / YUXIU / "文字/作品動機.md"
    text = path.read_text("utf-8")
    path.write_bytes(
        ("<!-- 筆記 -->\n" + text).replace("\n", "\r\n").encode("utf-8-sig")
    )

    result = run(complete_project, "check", "育秀盃")

    assert result.returncode == 0, result.stdout


def test_confirm_shows_the_text_and_refuses_an_empty_one(
    complete_project: Path,
) -> None:
    result = run(complete_project, "check", "育秀盃", "--confirm", "作品動機")
    assert result.returncode == 0
    assert "八十多本書" in result.stdout

    (complete_project / YUXIU / "文字/作品動機.md").write_text("", "utf-8")
    result = run(complete_project, "check", "育秀盃", "--confirm", "作品動機")
    assert result.returncode == 1
    assert "[文字/作品動機.md] 還沒有內容" in result.stdout

    result = run(complete_project, "check", "育秀盃", "--confirm", "動機")
    assert result.returncode == 2
    assert "作品動機" in result.stderr


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("作品動機", "字" * 199, "現在 199 字，要 200～300 字"),
        ("作品動機", "字" * 301, "現在 301 字，要 200～300 字"),
        ("作品說明_中文", "字" * 249, "現在 249 字，要 250～300 字"),
        ("作品說明_英文", "word " * 151, "現在 151 個單字，要 120～150 個單字"),
        ("作品說明_英文", "word " * 130 + "中文", "有中文"),
        ("執行計劃", "字" * 301, "現在 301 字，要 200～300 字"),
        ("功能介紹", "字" * 399, "現在 399 字，要 400～600 字"),
        ("預期結果", "字" * 199, "現在 199 字，要 200～300 字"),
        ("作品名稱_中文", "圖書\n小幫手", "只能寫一行"),
        ("作品名稱_中文", "很長的名稱" * 25, "合計"),
        ("其它競賽", "| 比賽 | 結果 |\n|---|---|", "表格"),
        ("其它競賽", "參加過 *校內* 比賽", "斜體"),
        ("其它競賽", "參加過***校內***比賽", "斜體"),
        ("其它競賽", "參加過 _校內_ 比賽", "底線"),
        ("其它競賽", "參加過 __校內__ 比賽", "底線"),
        ("其它競賽", "參加過~~校內~~比賽", "刪除線"),
        ("其它競賽", "參加過**校內比賽", "沒有成對"),
        ("其它競賽", "參加過校內比賽，算出 2**3 和 4**2", "沒有成對"),
        ("其它競賽", "#參加過校內比賽", "標題記號"),
        ("其它競賽", "參加過校內比賽\n\n###", "標題記號"),
        ("作品動機", "字" * 200 + "\n\n" + "ｗｏｒｄ " * 150, "現在 350 字"),
        ("作品動機", "word " * 250, "要用中文寫"),
        ("作品名稱_中文", "Library Buddy", "要用中文寫"),
        ("作品名稱_中文", "還沒決定", "暫時的文字"),
        ("作品名稱_英文", "???", "暫時的文字"),
        ("作品名稱_英文", "TBD", "暫時的文字"),
        ("其它競賽", "待補", "暫時的文字"),
    ],
)
def test_text_rules(complete_project: Path, name: str, text: str, message: str) -> None:
    write_confirmed(complete_project, name, text)

    assert_draft(complete_project, message)


# VC-592 留言裡的底線表格，一列一個以上的例子。
@pytest.mark.parametrize(
    "text",
    [
        "參加過 _校內_ 比賽",
        "參加過（_校內_）比賽",
        "參加過 __校內__ 比賽",
        "我們_校內_比賽",
        "我們__校內__比賽",
        "我們_校內_",
        "_校內_比賽",
        "我們_校內 比賽_。",
        "_校內 比賽_很好",
        "我們_school_比賽",
        "參加過 _user_name_ 比賽",
        "名稱是____",
    ],
)
def test_underline_marks(complete_project: Path, text: str) -> None:
    (complete_project / YUXIU / "文字/其它競賽.md").write_text(text, "utf-8")

    result = run(complete_project, "check", "育秀盃", "--confirm", "其它競賽")

    assert "底線記號" in result.stdout


@pytest.mark.parametrize(
    "text",
    [
        "名稱是 user_name_list",
        "變數user_name_list裡",
        "程式是__init__.py和 _data_.csv",
        "檔案是 成果_校內_最終.pdf",
        "看圖_1，再看 _private 這個變數",
        "看圖_1 和 圖_2，變數是 _id、_x",
    ],
)
def test_underlines_in_ordinary_names_are_kept(
    complete_project: Path, text: str
) -> None:
    write_confirmed(complete_project, "其它競賽", text)

    assert run(complete_project, "make", "育秀盃").returncode == 0
    printed = pdf_text(complete_project / OUTPUT / "YS24-0099_企劃書.pdf")
    assert re.sub(r"\s", "", text) in printed


@pytest.mark.parametrize("team", ["無名小隊", "尚未成功隊", "未來學堂隊", "2048"])
def test_team_names_that_look_like_placeholders(
    complete_project: Path, team: str
) -> None:
    edit(complete_project, "基本資料.md", "雲朵實驗隊", team)

    result = run(complete_project, "check", "育秀盃")

    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    ("text", "count"),
    [
        ("3,000", 1),
        ("1,234,567.5 元", 2),
        ("12:30", 1),
        ("12：30", 1),
        ("１２:３０:１５", 1),
        ("100，200", 2),
        ("1,2,3", 3),
        ("3:2", 2),
        ("2026-12-31", 1),
    ],
)
def test_a_number_counts_as_one(complete_project: Path, text: str, count: int) -> None:
    (complete_project / YUXIU / "文字/作品動機.md").write_text(
        "字" * 100 + " " + text, "utf-8"
    )

    result = run(complete_project, "check", "育秀盃", "--confirm", "作品動機")

    assert f"現在 {100 + count} 字" in result.stdout


@pytest.mark.parametrize("count", [200, 300])
def test_word_limits_are_inclusive(complete_project: Path, count: int) -> None:
    # 標點、清單的編號和粗體記號不算字；英文單字和數字各算 1。
    text = f"1. **AI-powered**，2026。\n\n{'字' * (count - 2)}"
    write_confirmed(complete_project, "作品動機", text)

    result = run(complete_project, "check", "育秀盃")

    assert result.returncode == 0, result.stdout


def test_more_than_ten_pages(complete_project: Path) -> None:
    write_confirmed(complete_project, "功能介紹", "很長的一段文字。\n\n" * 400)

    assert_draft(complete_project, "10 頁")


def test_file_that_is_too_large(complete_project: Path) -> None:
    # 作品圖先變成 A3 的 JPEG 才放進企劃書，所以要多一張畫面，再用縮小後還是很雜的圖片，才會太大。
    edit(
        complete_project,
        "圖片說明.md",
        "## 作品圖1",
        "## 畫面3\n檔案：清單畫面.png\n說明：待放清單\n示意圖：否\n\n## 作品圖1",
    )
    confirm(complete_project, "圖片說明")
    pictures = complete_project / "比賽文件/圖片"
    draw_picture(pictures / "清單畫面.png", (900, 1600), "#79b791")
    for path in pictures.iterdir():
        noise = [Image.effect_noise((1400, 1400), 200) for _ in "RGB"]
        Image.merge("RGB", noise).save(path)

    assert_draft(complete_project, "[企劃書] 檔案有", "5,000,000 位元組")


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("檔案：海報拍照.png", "檔案：", "海報畫面1：還沒填「檔案」"),
        ("檔案：海報拍照.png", "檔案：沒有這張.png", "找不到圖片「沒有這張.png」"),
        ("檔案：海報拍照.png", "檔案：../育秀盃/基本資料.md", "比賽文件/圖片"),
        ("檔案：海報拍照.png", "檔案：海報地圖.png", "兩張海報畫面是同一張"),
        ("示意圖：是", "示意圖：可能", "示意圖"),
        ("## 作品圖2", "## 作品圖3", "不認得標題「作品圖3」"),
        ("檔案：作品圖二.png", "檔案：作品圖一.png", "兩張作品圖是同一張"),
        ("說明：三個主要畫面", "說明：Main screens", "作品圖2：說明這一段要用中文寫"),
        ("說明：三個主要畫面", "說明：三個 *主要* 畫面", "作品圖2：說明不能用斜體"),
        ("說明：三個主要畫面", "說明：待補", "作品圖2：說明是暫時的文字"),
    ],
)
def test_picture_rules(
    complete_project: Path, old: str, new: str, message: str
) -> None:
    edit(complete_project, "圖片說明.md", old, new)
    confirm(complete_project, "圖片說明")

    assert_draft(complete_project, message)


@pytest.mark.parametrize(
    ("name", "file"), [("圖片說明", "圖片說明.md"), ("海報", "海報.md")]
)
def test_confirm_refuses_an_empty_template(
    complete_project: Path, tmp_path: Path, name: str, file: str
) -> None:
    empty = tmp_path / "空的"
    empty.mkdir()
    run(empty, "init", "育秀盃")
    template = (empty / YUXIU / file).read_text("utf-8")
    (complete_project / YUXIU / file).write_text(template, "utf-8")

    result = run(complete_project, "check", "育秀盃", "--confirm", name)

    assert result.returncode == 1
    assert f"[{file}] 還沒有內容" in result.stdout
    assert f"[{file}] 確認以後又改過" in run(complete_project, "check", "育秀盃").stdout


def test_confirm_warns_about_empty_picture_fields(complete_project: Path) -> None:
    edit(complete_project, "圖片說明.md", "說明：三個主要畫面", "說明：")
    edit(complete_project, "圖片說明.md", "檔案：海報拍照.png", "檔案：")

    result = run(complete_project, "check", "育秀盃", "--confirm", "圖片說明")

    assert result.returncode == 0
    assert "作品圖2：還沒填「說明」" in result.stdout
    assert "海報畫面1：還沒填「檔案」" in result.stdout


def test_content_that_the_student_does_not_know(complete_project: Path) -> None:
    """太短的文字和缺一格的海報可以確認。內容會放進草稿，只列出缺的部分。"""
    write_confirmed(complete_project, "作品動機", "我們有兩位組員在圖書館當小義工。")
    path = complete_project / YUXIU / "海報.md"
    before, _, _ = path.read_text("utf-8").partition("## 接下來1")
    path.write_text(before + "## 接下來1\n時間：1 月上旬\n事：語音找書\n", "utf-8")
    confirm(complete_project, "海報")
    assert_draft(
        complete_project, "[文字/作品動機.md] 現在", "接下來1（英文）：還沒有內容"
    )
    result = run(complete_project, "check", "育秀盃")
    assert "有 2 件事要改" in result.stdout
    assert "還沒確認" not in result.stdout


def test_broken_picture(complete_project: Path) -> None:
    (complete_project / "比賽文件/圖片/海報拍照.png").write_text("不是圖片", "utf-8")

    assert_draft(complete_project, "打不開圖片「海報拍照.png」")


def test_all_problems_are_listed_at_once(tmp_path: Path) -> None:
    run(tmp_path, "init", "育秀盃")

    result = run(tmp_path, "check", "育秀盃")

    assert result.returncode == 1
    for message in (
        "競賽編號",
        "隊伍名稱",
        "舊作聲明",
        "作品動機.md",
        "海報畫面1",
        "作品圖2",
    ):
        assert message in result.stdout
    assert "] 畫面2" not in result.stdout


def test_text_is_never_run_as_html(complete_project: Path) -> None:
    write_confirmed(complete_project, "其它競賽", "無 <b>標籤</b> & <script>1</script>")

    assert run(complete_project, "make", "育秀盃").returncode == 0
    text = pdf_text(complete_project / OUTPUT / "YS24-0099_企劃書.pdf")
    assert "<b>標籤</b>&<script>1</script>" in text


def test_old_files_do_not_stay_next_to_new_ones(complete_project: Path) -> None:
    run(complete_project, "make", "育秀盃")
    for name in ("我的筆記.txt", "backup_企劃書.pdf"):
        (complete_project / OUTPUT / name).write_text("學生自己的檔案", "utf-8")
    edit(complete_project, "基本資料.md", "隊伍名稱：雲朵實驗隊", "隊伍名稱：")

    run(complete_project, "make", "育秀盃")

    assert outputs(complete_project) == {
        "草稿_YS24-0099_企劃書.pdf",
        "草稿_YS24-0099_作品名稱和說明.txt",
        "草稿_YS24-0099_海報.jpg",
        "草稿_YS24-0099_圖片1.jpg",
        "草稿_YS24-0099_圖片2.jpg",
        "我的筆記.txt",
        "backup_企劃書.pdf",
    }


def test_a_file_of_the_student_with_the_same_name_is_kept(
    complete_project: Path,
) -> None:
    run(complete_project, "make", "育秀盃")
    before = outputs(complete_project)
    edit(complete_project, "基本資料.md", "YS24-0099", "YS24-0100")
    own = complete_project / OUTPUT / "YS24-0100_企劃書.pdf"
    own.write_text("學生自己的檔案", "utf-8")

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 2
    assert "YS24-0100_企劃書.pdf" in result.stderr and "改名" in result.stderr
    assert own.read_text("utf-8") == "學生自己的檔案"
    assert outputs(complete_project) == before | {own.name}
    # 舊的檔案還在，所以舊的清單也還在。
    assert (complete_project / YUXIU / "最後的清單.md").is_file()

    own.rename(own.with_name("我的企劃書.pdf"))
    assert run(complete_project, "make", "育秀盃").returncode == 0
    assert (complete_project / OUTPUT / "我的企劃書.pdf").is_file()


def test_broken_files_are_explained(complete_project: Path) -> None:
    path = complete_project / YUXIU / "文字/作品動機.md"
    path.write_bytes("動機".encode("cp950"))
    assert "UTF-8" in run(complete_project, "check", "育秀盃").stdout

    (complete_project / "比賽文件/確認紀錄.json").write_text("{壞掉", "utf-8")
    result = run(complete_project, "check", "育秀盃")
    assert result.returncode == 2
    assert "確認紀錄.json" in result.stderr


def test_folder_was_not_created(tmp_path: Path) -> None:
    result = run(tmp_path, "make", "育秀盃")

    assert result.returncode == 2
    assert "init 育秀盃" in result.stderr


def test_chrome_is_missing(complete_project: Path) -> None:
    edit(complete_project, "基本資料.md", "隊伍名稱：雲朵實驗隊", "隊伍名稱：")
    missing = str(complete_project / "沒有/chrome.exe")

    result = run(complete_project, "make", "育秀盃", CHROME_PATH=missing)

    assert result.returncode == 2
    assert "請安裝 Google Chrome" in result.stderr
    # 沒有 Chrome 也要先看到其他要改的地方。
    assert "隊伍名稱" in result.stdout
    assert outputs(complete_project) == set()


def test_chrome_path_that_cannot_run(complete_project: Path) -> None:
    broken = complete_project / "chrome.exe"
    broken.write_text("不是程式", "utf-8")

    result = run(complete_project, "check", "育秀盃", CHROME_PATH=str(broken))

    assert result.returncode == 2
    assert "請安裝 Google Chrome" in result.stderr


def test_ordinary_symbols_are_kept(complete_project: Path) -> None:
    text = "參加過**校內**比賽，用了鏡頭*1、馬達*2，盒子是長*寬*高，程式是 __init__.py 和 user_name_list"
    write_confirmed(complete_project, "其它競賽", text)

    assert run(complete_project, "make", "育秀盃").returncode == 0
    printed = pdf_text(complete_project / OUTPUT / "YS24-0099_企劃書.pdf")
    assert re.sub(r"\s", "", text.replace("**", "")) in printed


def test_competition_number_that_changes_only_in_case(complete_project: Path) -> None:
    run(complete_project, "make", "育秀盃")
    edit(complete_project, "基本資料.md", "YS24-0099", "ys24-0099")

    assert run(complete_project, "make", "育秀盃").returncode == 0
    assert outputs(complete_project) == {
        "ys24-0099_企劃書.pdf",
        "ys24-0099_作品名稱和說明.txt",
        "ys24-0099_海報.jpg",
        "ys24-0099_圖片1.jpg",
        "ys24-0099_圖片2.jpg",
    }


def test_common_markdown_habits_still_look_right(complete_project: Path) -> None:
    edit(
        complete_project,
        "基本資料.md",
        "隊伍名稱：雲朵實驗隊",
        "- **隊伍名稱**： **雲朵實驗隊**",
    )
    edit(
        complete_project,
        "基本資料.md",
        "舊作聲明：未使用",
        "** 舊作聲明 **：** 未使用 **",
    )
    edit(complete_project, "文字/執行計劃.md", "### 執行方法", "###執行方法")
    edit(
        complete_project,
        "圖片說明.md",
        "說明：三個主要畫面",
        "**說明：** 三個**主要**畫面",
    )
    confirm(complete_project, "執行計劃", "圖片說明")

    assert run(complete_project, "make", "育秀盃").returncode == 0
    text = pdf_text(complete_project / OUTPUT / "YS24-0099_企劃書.pdf")
    for value in ("雲朵實驗隊", "執行方法", "三個主要畫面"):
        assert value in text
    assert "**" not in text and "#" not in text


def architecture_page(
    project: Path, name: str = "YS24-0099_企劃書.pdf"
) -> pymupdf.Page:
    """有系統架構圖圖說的那一頁。"""
    pdf = pymupdf.open(project / OUTPUT / name)
    return next(page for page in pdf if "系統架構圖" in page.get_text())


def test_architecture_is_drawn_in_the_proposal(complete_project: Path) -> None:
    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout
    page = architecture_page(complete_project)
    text = re.sub(r"\s", "", page.get_text())
    # 圖、圖說和標題在同一頁，圖裡的字是真的文字。
    for words in ("手機網頁", "語言模型", "館藏清單", "書背照片", "系統架構圖（號碼"):
        assert words in text
    for english in ("Languagemodel", "Spinephoto"):
        assert english not in text
    drawn = [
        span
        for block in page.get_text("dict")["blocks"]
        for line in block.get("lines", [])
        for span in line["spans"]
        if "索書號" == span["text"].replace("\u200b", "").strip()
    ]
    assert drawn and all(span["size"] >= 8.9 for span in drawn)


def test_architecture_waits_until_the_poster_is_confirmed(
    complete_project: Path,
) -> None:
    edit(complete_project, "海報.md", "書背照片", "書的照片")

    assert_draft(complete_project, "[海報.md] 確認以後又改過")

    text = re.sub(
        r"\s",
        "",
        architecture_page(complete_project, "草稿_YS24-0099_企劃書.pdf").get_text(),
    )
    assert "系統架構圖（尚未填寫或尚未確認）" in text
    # 只有架構圖有的字。「語言模型」在功能介紹裡也有。
    assert "書的照片" not in text and "送出照片" not in text


def test_old_architecture_picture_is_only_a_reminder(complete_project: Path) -> None:
    path = complete_project / YUXIU / "圖片說明.md"
    old = "## 架構圖\n檔案：不見了.png\n說明：\n示意圖：可能\n\n"
    path.write_text(old + path.read_text("utf-8"), "utf-8")
    confirm(complete_project, "圖片說明")

    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout
    assert "「## 架構圖」這一段不用了" in result.stdout
    assert "可以刪掉這一段" in result.stdout


def fake_chrome(project: Path, message: str, code: int) -> str:
    """一打開就關掉的 Chrome，和沙箱裡的 Chrome 一樣什麼都不產生。"""
    if os.name == "nt":
        program = project / "fake.cmd"
        program.write_text(f"@echo {message} 1>&2\n@exit /b {code}\n", "ascii")
    else:
        program = project / "fake.sh"
        program.write_text(f"#!/bin/sh\necho '{message}' >&2\nexit {code}\n", "ascii")
        program.chmod(0o755)
    return str(program)


@pytest.mark.parametrize(
    ("message", "reason"),
    [
        ("FATAL:platform_channel.cc Check failed: (0x5)", "沙箱擋住了 Chrome"),
        ("FATAL: Operation not permitted", "沙箱擋住了 Chrome"),
        ("FATAL: something else", "Chrome 一打開就關掉了（結束碼 7）"),
    ],
)
def test_chrome_that_cannot_start_says_why(
    complete_project: Path, message: str, reason: str
) -> None:
    chrome = fake_chrome(complete_project, message, 7)

    result = run(complete_project, "make", "育秀盃", CHROME_PATH=chrome)

    assert result.returncode == 2
    assert reason in result.stderr
    assert "在沙箱外面再執行一次" in result.stderr
    assert "更新" not in result.stderr


def test_chrome_that_is_not_allowed_to_run_says_why(complete_project: Path) -> None:
    chrome = complete_project / "blocked.exe"
    chrome.write_bytes(b"MZ")
    if os.name == "nt":
        # S-1-1-0 是每一個人，(X) 是執行。
        subprocess.run(
            ["icacls", str(chrome), "/deny", "*S-1-1-0:(X)"],
            check=True,
            capture_output=True,
        )
    else:
        chrome.chmod(0o644)

    result = run(complete_project, "make", "育秀盃", CHROME_PATH=str(chrome))

    assert result.returncode == 2
    assert "沙箱擋住了 Chrome" in result.stderr
    assert "在沙箱外面再執行一次" in result.stderr
    assert "請安裝" not in result.stderr


def test_old_chrome_without_output_asks_for_an_update(complete_project: Path) -> None:
    chrome = fake_chrome(complete_project, "done", 0)

    result = run(complete_project, "make", "育秀盃", CHROME_PATH=chrome)

    assert result.returncode == 2
    assert "請更新 Google Chrome" in result.stderr
    assert "沙箱" not in result.stderr


def test_blocked_temporary_folder_says_why(complete_project: Path) -> None:
    # 沙箱裡，Python 剛建立的暫存資料夾也寫不進去。
    blocked = complete_project / "sitecustomize.py"
    blocked.write_text(
        "import os, tempfile\n"
        "def refuse(*args, **options):\n"
        "    raise PermissionError(\n"
        "        13, 'denied', os.path.join(tempfile.gettempdir(), 'tmp1', 'a'))\n"
        "tempfile.mkdtemp = refuse\n",
        "utf-8",
    )

    result = run(complete_project, "make", "育秀盃", PYTHONPATH=str(complete_project))

    assert result.returncode == 2
    assert "在沙箱外面再執行一次" in result.stderr
    assert "關掉正在使用它的程式" not in result.stderr


def test_curly_quotes_in_english_are_narrow(complete_project: Path) -> None:
    words = "It’s the student’s “Help Me” button. " + "word " * 114
    write_confirmed(complete_project, "作品說明_英文", words)

    assert run(complete_project, "make", "育秀盃").returncode == 0

    with pymupdf.open(complete_project / OUTPUT / "YS24-0099_企劃書.pdf") as pdf:
        spans = [
            span
            for page in pdf
            for block in page.get_text("rawdict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
        ]
    quotes = [
        (char["bbox"][2] - char["bbox"][0]) / span["size"]
        for span in spans
        for char in span["chars"]
        if char["c"] in "’“”"
    ]
    assert len(quotes) >= 4
    # 全形的引號和一個中文字一樣寬，是 1。
    assert max(quotes) < 0.6


@pytest.mark.parametrize("word", ["就能", "才能", "也能", "會"])
def test_small_words_stay_with_the_next_word(complete_project: Path, word: str) -> None:
    # 沒有特別處理時，這個字會剛好留在一行的最後。
    sentence = f"打一句話，{word}看到同類失物"
    poster = complete_project / YUXIU / "海報.md"
    text = poster.read_text("utf-8")
    head, main = text.split("## 主體", 1)
    main = re.sub("做什麼：.*", f"做什麼：{sentence}", main, count=1)
    poster.write_text(f"{head}## 主體{main}", "utf-8")
    confirm(complete_project, "海報")

    assert run(complete_project, "make", "育秀盃").returncode == 0

    with pymupdf.open(complete_project / OUTPUT / "YS24-0099_企劃書.pdf") as pdf:
        text = "\n".join(page.get_text() for page in pdf)
    lines = [line.replace("\u200b", "").strip() for line in text.splitlines()]
    assert sentence not in lines, "這個例子沒有換行，測不到"
    assert [line for line in lines if f"{word}看到" in line]
