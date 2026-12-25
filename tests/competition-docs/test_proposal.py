"""育秀盃的企劃書 PDF、作品說明和檢查。"""

import re
from pathlib import Path

import pymupdf
import pytest
from helpers import confirm, run
from PIL import Image

YUXIU = "比賽文件/育秀盃"
OUTPUT = f"{YUXIU}/產生的檔案"
CHAPTERS = [
    "作品說明介紹",
    "作品動機",
    "執行計劃（使用 AI 工具、執行方法）",
    "功能介紹、系統架構、操作介面、規格說明",
    "預期結果、用途、影響、效益",
    "作品圖",
    "參與其它競賽、修改舊作說明",
]


def outputs(project: Path) -> set[str]:
    return {path.name for path in (project / OUTPUT).iterdir()}


def pdf_text(path: Path) -> str:
    """PDF 的文字，去掉換行和空白，才不會受到斷行影響。"""
    with pymupdf.open(path) as pdf:
        return re.sub(r"\s", "", "".join(page.get_text() for page in pdf))


def edit(project: Path, name: str, old: str, new: str) -> None:
    path = project / YUXIU / name
    text = path.read_text("utf-8")
    assert old in text
    path.write_text(text.replace(old, new), "utf-8")


def write_confirmed(project: Path, name: str, text: str) -> None:
    (project / YUXIU / f"文字/{name}.md").write_text(text, "utf-8")
    confirm(project, name)


def assert_draft(project: Path, *messages: str) -> None:
    """make 產生草稿、回傳 1，並說明要改什麼。"""
    result = run(project, "make", "育秀盃")
    assert result.returncode == 1, result.stdout + result.stderr
    for message in messages:
        assert message in result.stdout
    assert "要改：" in result.stdout
    names = outputs(project)
    assert names and all(name.startswith("草稿_") for name in names)
    assert any(name.endswith("企劃書.pdf") for name in names)


def test_complete_work_becomes_a_proposal(complete_project: Path) -> None:
    result = run(complete_project, "make", "育秀盃")

    assert result.returncode == 0, result.stdout + result.stderr
    assert outputs(complete_project) == {
        "YS24-0099_企劃書.pdf",
        "YS24-0099_作品名稱和說明.txt",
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
            span
            for page in pdf
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
            if span["text"].strip()
        ]
        pictures = {image[0] for page in pdf for image in page.get_images()}
    body = [span for span in spans if "看懂索書號" in span["text"]]
    assert body and body[0]["size"] == pytest.approx(12, abs=0.1)
    assert min(span["size"] for span in spans) == pytest.approx(12, abs=0.1)
    assert len(pictures) == 5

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

    # 完整的例子裡，畫面2 和作品圖1 是示意圖。
    text = pdf_text(complete_project / OUTPUT / "YS24-0099_企劃書.pdf")
    assert text.count("示意圖") == 2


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
    ],
)
def test_text_rules(complete_project: Path, name: str, text: str, message: str) -> None:
    write_confirmed(complete_project, name, text)

    assert_draft(complete_project, message)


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
    for path in (complete_project / "比賽文件/圖片").iterdir():
        Image.effect_noise((2000, 2000), 120).convert("RGB").save(path)

    assert_draft(complete_project, "5,000,000 位元組")


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("檔案：架構圖.png", "檔案：", "架構圖：還沒填「檔案」"),
        ("檔案：架構圖.png", "檔案：沒有這張.png", "找不到圖片「沒有這張.png」"),
        ("檔案：架構圖.png", "檔案：../育秀盃/基本資料.md", "比賽文件/圖片"),
        ("示意圖：是", "示意圖：可能", "示意圖"),
        ("## 作品圖2", "## 作品圖3", "不認得標題「作品圖3」"),
        ("檔案：作品圖二.png", "檔案：作品圖一.png", "兩張作品圖是同一張"),
    ],
)
def test_picture_rules(
    complete_project: Path, old: str, new: str, message: str
) -> None:
    edit(complete_project, "圖片說明.md", old, new)
    confirm(complete_project, "圖片說明")

    assert_draft(complete_project, message)


def test_broken_picture(complete_project: Path) -> None:
    (complete_project / "比賽文件/圖片/架構圖.png").write_text("不是圖片", "utf-8")

    assert_draft(complete_project, "打不開圖片「架構圖.png」")


def test_all_problems_are_listed_at_once(tmp_path: Path) -> None:
    run(tmp_path, "init", "育秀盃")

    result = run(tmp_path, "check", "育秀盃")

    assert result.returncode == 1
    for message in (
        "競賽編號",
        "隊伍名稱",
        "舊作聲明",
        "作品動機.md",
        "架構圖",
        "作品圖2",
    ):
        assert message in result.stdout
    assert "畫面2" not in result.stdout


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
        "我的筆記.txt",
        "backup_企劃書.pdf",
    }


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
