"""把扶輪盃的內容填進主辦的 pptx：內容、位置和規則。"""

import io
import re
from pathlib import Path

import pytest
from helpers import run
from PIL import Image
from pptx import Presentation
from pptx.shapes.base import BaseShape
from pptx.util import Cm
from rotary_helpers import (
    BOXES,
    CHECKLIST,
    CONFIRM_ALL,
    DRAFT,
    LABELS,
    PICTURES,
    ROTARY,
    TEMPLATE,
    TEXTS,
    added,
    confirm,
    pptx_files,
    text_of,
    write_text,
)

GAP = 0.05  # 公分，四捨五入的誤差


def in_section(shape: BaseShape, title: str) -> bool:
    """整個圖形在格子裡，而且在標題的下面。"""
    left, top = shape.left / Cm(1), shape.top / Cm(1)
    right, bottom = left + shape.width / Cm(1), top + shape.height / Cm(1)
    x, y, width, height = BOXES[title]
    heading = LABELS[title][1] + LABELS[title][3]
    return (
        left >= x - GAP
        and top >= heading - GAP
        and right <= x + width + GAP
        and bottom <= y + height + GAP
    )


def overlap(a: BaseShape, b: BaseShape) -> bool:
    return (
        a.left < b.left + b.width
        and b.left < a.left + a.width
        and a.top < b.top + b.height
        and b.top < a.top + a.height
    )


def assert_layout(shapes: list[BaseShape]) -> None:
    assert all(any(in_section(s, title) for title in BOXES) for s in shapes)
    pairs = [(a, b) for i, a in enumerate(shapes) for b in shapes[i + 1 :]]
    assert not [(a.name, b.name) for a, b in pairs if overlap(a, b)]


def test_every_field_goes_into_its_own_section(rotary_project: Path) -> None:
    # 電腦沒有 Chrome 也可以做。
    result = run(rotary_project, "make", "扶輪盃", CHROME_PATH="沒有這個檔案")

    assert result.returncode == 0, result.stdout + result.stderr
    assert pptx_files(rotary_project) == [TEMPLATE]
    shapes = added(rotary_project / "比賽文件" / TEMPLATE)
    for title, text in TEXTS.items():
        first_line = text.splitlines()[0].removeprefix("1. ")
        found = [shape for shape in shapes if first_line in text_of(shape)]
        assert len(found) == 1, title
        assert in_section(found[0], title)
    pictures = [shape for shape in shapes if shape.shape_type == 13]
    assert len(pictures) == 3
    assert sum(in_section(p, "研究架構與方法") for p in pictures) == 1
    assert sum(in_section(p, "研究成果展示") for p in pictures) == 2
    assert_layout(shapes)


def test_only_mock_pictures_get_the_mark(rotary_project: Path) -> None:
    assert run(rotary_project, "make", "扶輪盃").returncode == 0

    marked = {}
    for shape in added(rotary_project / "比賽文件" / TEMPLATE):
        if shape.shape_type == 13:
            image = Image.open(io.BytesIO(shape.image.blob)).convert("RGB")
            corner = image.crop((image.width * 3 // 4, 0, image.width, 40))
            colors = corner.resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
            marked[shape._element.nvPicPr.cNvPr.get("descr")] = colors != (
                255,
                255,
                255,
            )
    assert marked == {
        "照片送到伺服器再比對": False,
        "拍下書背的畫面": False,
        "書架位置的畫面": True,
    }


@pytest.mark.parametrize("size", [(400, 1600), (3000, 500), (120, 100)])
def test_longest_texts_and_odd_pictures_fit(
    rotary_project: Path, size: tuple[int, int]
) -> None:
    long = {
        "研究題目": "題" * 30,
        "研究動機與目的": "動" * 90 + "。\n\n" + "目" * 90,
        "研究架構與方法": "架" * 75 + "。\n\n" + "法" * 75,
        "研究創新亮點": "\n".join(f"{n}. {'亮' * 40}" for n in (1, 2, 3)),
        "研究成果展示": "成" * 80,
    }
    folder = rotary_project / ROTARY
    for name, text in long.items():
        (folder / f"文字/{name}.md").write_text(text, "utf-8")
    captions = re.sub("說明：.*", f"說明：{'圖' * 30}", PICTURES)
    (folder / "圖片說明.md").write_text(captions, "utf-8")
    for file in ("架構圖", "拍照畫面", "地圖畫面"):
        color = "red" if file == "拍照畫面" else "blue"
        Image.new("RGB", size, color).save(rotary_project / f"比賽文件/圖片/{file}.png")
    confirm(rotary_project, *CONFIRM_ALL)

    result = run(rotary_project, "make", "扶輪盃")

    assert result.returncode == 0, result.stdout + result.stderr
    shapes = added(rotary_project / "比賽文件" / TEMPLATE)
    assert_layout(shapes)
    sizes = [
        run_.font.size.pt
        for shape in shapes
        if shape.has_text_frame
        for paragraph in shape.text_frame.paragraphs
        for run_ in paragraph.runs
    ]
    assert min(sizes) >= 24


def test_text_that_does_not_fit_makes_a_draft(rotary_project: Path) -> None:
    write_text(rotary_project, "研究題目", "用Internationalization" * 14 + "找書")

    result = run(rotary_project, "make", "扶輪盃")

    assert result.returncode == 1
    assert "[文字/研究題目.md] 文字太長，主辦的格子放不下" in result.stdout
    assert_layout(added(rotary_project / "比賽文件" / DRAFT))


def test_every_rule_says_what_to_change(rotary_project: Path) -> None:
    folder = rotary_project / ROTARY
    for name, text in {
        "研究題目": "題" * 31,
        "研究動機與目的": "動" * 119,
        "研究架構與方法": "架" * 151,
        "研究創新亮點": f"1. 不用買設備\n2. {'亮' * 41}\n3. 很快",
        "研究成果展示": "",
    }.items():
        (folder / f"文字/{name}.md").write_text(text, "utf-8")
    pictures = PICTURES.replace("架構圖.png", "沒有這張.png")
    pictures = pictures.replace("地圖畫面.png", "拍照畫面.png")
    pictures = pictures.replace("說明：書架位置的畫面", "說明：")
    pictures = pictures.replace("示意圖：否", "示意圖：可能")
    (folder / "圖片說明.md").write_text(pictures, "utf-8")

    result = run(rotary_project, "check", "扶輪盃")

    assert result.returncode == 1
    for message in (
        "[文字/研究題目.md] 現在 31 字，最多 30 字\n   要改：刪掉 1 字以上",
        "[文字/研究動機與目的.md] 現在 119 字，要 120～180 字\n   要改：再加 1 字以上",
        "[文字/研究架構與方法.md] 現在 151 字，要 100～150 字",
        "[文字/研究創新亮點.md] 亮點2：現在 41 字，最多 40 字",
        "[文字/研究成果展示.md] 還沒有內容",
        "[圖片說明.md] 架構圖：找不到圖片「沒有這張.png」",
        "[圖片說明.md] 成果圖2：還沒填「說明」",
        "[圖片說明.md] 成果圖1：示意圖不能是「可能」",
        "[文字/研究題目.md] 確認以後又改過",
        "check 扶輪盃 --confirm 研究題目",
    ):
        assert message in result.stdout
    assert pptx_files(rotary_project) == [TEMPLATE]
    assert not added(rotary_project / "比賽文件" / TEMPLATE)


def test_exactly_three_highlights_and_two_different_pictures(
    rotary_project: Path,
) -> None:
    (rotary_project / ROTARY / "文字/研究創新亮點.md").write_text(
        "1. 很快\n2. 很準", "utf-8"
    )
    (rotary_project / ROTARY / "圖片說明.md").write_text(
        PICTURES.replace("地圖畫面.png", "拍照畫面.png"), "utf-8"
    )
    confirm(rotary_project, "研究創新亮點", "圖片說明")

    result = run(rotary_project, "check", "扶輪盃")

    assert result.returncode == 1
    assert "[文字/研究創新亮點.md] 要剛好 3 點" in result.stdout
    assert "兩張成果圖是同一張" in result.stdout


def test_only_known_texts_with_content_can_be_confirmed(rotary_project: Path) -> None:
    unknown = run(rotary_project, "check", "扶輪盃", "--confirm", "作品動機")
    assert unknown.returncode == 2
    assert "研究題目" in unknown.stderr

    (rotary_project / ROTARY / "文字/研究題目.md").write_text("", "utf-8")
    empty = run(rotary_project, "check", "扶輪盃", "--confirm", "研究題目")
    assert empty.returncode == 1
    assert "沒有記錄任何確認" in empty.stdout


def test_school_names_are_allowed(rotary_project: Path) -> None:
    (rotary_project / "比賽文件/名字檔.txt").write_text("海風高中\n", "utf-8")
    write_text(rotary_project, "研究題目", "海風高中的找書系統")

    result = run(rotary_project, "make", "扶輪盃")

    assert result.returncode == 0, result.stdout
    texts = [text_of(s) for s in added(rotary_project / "比賽文件" / TEMPLATE)]
    assert "海風高中的找書系統" in texts


def test_checklist_says_what_is_next_and_the_dates(rotary_project: Path) -> None:
    run(rotary_project, "make", "扶輪盃")

    text = (rotary_project / CHECKLIST).read_text("utf-8")
    assert "檢查全部通過" in text
    assert "填組別、學校和組員" in text
    assert "把示意圖換成真的截圖：成果圖2" in text
    assert "找人試用作品" in text
    assert "問老師" in text
    dates = text[text.index("## 之後的日期") :]
    assert re.findall(r"^- (\S+)", dates, re.MULTILINE) == [
        "2027-01-08：扶輪盃報名截止。把原型概念說明和家長同意書交給老師。",
        "2027-01-21",
        "2027-01-22",
    ]
    assert dates.count("中午 12 點") == 2


def test_marks_become_bold_text_and_real_lists(rotary_project: Path) -> None:
    text = "### 為什麼做\n" + "動" * 100 + "**很重要**\n\n- " + "目" * 20
    write_text(rotary_project, "研究動機與目的", text)

    assert run(rotary_project, "make", "扶輪盃").returncode == 0

    (box,) = [
        s
        for s in added(rotary_project / "比賽文件" / TEMPLATE)
        if "很重要" in text_of(s)
    ]
    assert text_of(box).split("\n") == ["為什麼做", "動" * 100 + "很重要", "目" * 20]
    runs = [r for p in box.text_frame.paragraphs for r in p.runs]
    assert [r.text for r in runs if r.font.bold] == ["為什麼做", "很重要"]
    assert box.text_frame.paragraphs[2]._p.pPr.find("{*}buChar") is not None


def test_poster_opens_as_one_slide(rotary_project: Path) -> None:
    run(rotary_project, "make", "扶輪盃")

    presentation = Presentation(rotary_project / "比賽文件" / TEMPLATE)
    ids = [s.shape_id for s in presentation.slides[0].shapes]
    assert len(presentation.slides) == 1
    assert len(ids) == len(set(ids))


def test_grid_is_only_for_the_other_poster(rotary_project: Path) -> None:
    result = run(rotary_project, "grid", "扶輪盃")

    assert result.returncode == 2
    assert "grid 只給育秀盃用" in result.stderr
