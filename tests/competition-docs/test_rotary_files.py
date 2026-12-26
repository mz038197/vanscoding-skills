"""扶輪盃的 pptx 是學生的檔案：不弄丟學生填的內容，不對的檔案不動。"""

import io
import subprocess
import sys
import threading
import time
import zipfile
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path

import pytest
from helpers import run
from lxml import etree
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.opc.package import Part
from pptx.oxml.ns import qn
from pptx.presentation import Presentation as Pptx
from pptx.shapes.base import BaseShape
from pptx.slide import Slide
from pptx.util import Cm
from rotary_helpers import (
    BOXES,
    CHECKLIST,
    DRAFT,
    LABELS,
    ROTARY,
    STUDENT,
    TEMPLATE,
    TEXTS,
    added,
    fill_student_fields,
    layers,
    leaves,
    make_template,
    ours,
    pptx_files,
    short_name,
    student_values,
    text_of,
    write_text,
)


def assert_stops(project: Path, *messages: str) -> None:
    """make 和 check 都停下來，「比賽文件」裡的每個檔案都不變。"""
    docs = project / "比賽文件"
    before = {path: path.read_bytes() for path in docs.rglob("*") if path.is_file()}
    for command in ("make", "check"):
        result = run(project, command, "扶輪盃")
        assert result.returncode == 2, result.stdout + result.stderr
        for message in messages:
            assert message in result.stderr
        assert not any(
            value in result.stdout + result.stderr for value in STUDENT.values()
        )
        assert Path(TEMPLATE).stem not in result.stdout + result.stderr
    assert before == {p: p.read_bytes() for p in docs.rglob("*") if p.is_file()}


def media(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        return [name for name in archive.namelist() if "/media/" in name]


def test_making_again_keeps_the_student_work(rotary_project: Path) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    assert run(rotary_project, "make", "扶輪盃").returncode == 0
    fill_student_fields(path)
    presentation = Presentation(path)
    slide = presentation.slides[0]
    slide.shapes.add_textbox(Cm(5), Cm(5), Cm(5), Cm(2)).text_frame.text = "我們加的字"
    own = io.BytesIO()
    Image.new("RGB", (30, 30), "green").save(own, "PNG")
    slide.shapes.add_picture(own, Cm(1), Cm(1)).name = "我們的隊徽"
    presentation.save(path)
    first = [(s.name, text_of(s)) for s in added(path)]
    files = media(path)
    write_text(rotary_project, "研究題目", "換過的題目")

    result = run(rotary_project, "make", "扶輪盃")

    assert result.returncode == 0, result.stdout + result.stderr
    assert student_values(path) == STUDENT
    assert not any(value in result.stdout + result.stderr for value in STUDENT.values())
    shapes = [(s.name, text_of(s)) for s in added(path)]
    assert len(shapes) == len(first)
    # 學生加的圖形還是在最上面。
    assert shapes[-2:] == first[-2:]
    texts = [text for _, text in shapes]
    assert texts.count("換過的題目") == 1 and TEXTS["研究題目"] not in texts
    assert len(media(path)) == len(files)
    assert pptx_files(rotary_project) == [TEMPLATE]


def test_draft_is_the_same_file_with_a_prefix(rotary_project: Path) -> None:
    docs = rotary_project / "比賽文件"
    fill_student_fields(docs / TEMPLATE)
    title = rotary_project / ROTARY / "文字/研究題目.md"
    title.write_text("還沒給學生看過的題目", "utf-8")

    draft = run(rotary_project, "make", "扶輪盃")

    assert draft.returncode == 1
    assert "學生還沒確認" in draft.stdout or "確認以後又改過" in draft.stdout
    assert pptx_files(rotary_project) == [DRAFT]
    texts = [text_of(shape) for shape in added(docs / DRAFT)]
    assert "（尚未填寫或尚未確認）" in texts
    assert "還沒給學生看過的題目" not in texts
    assert "狀態：草稿" in (rotary_project / CHECKLIST).read_text("utf-8")
    assert run(rotary_project, "make", "扶輪盃").returncode == 1
    assert pptx_files(rotary_project) == [DRAFT]

    write_text(rotary_project, "研究題目", "學生同意的題目")
    done = run(rotary_project, "make", "扶輪盃")

    assert done.returncode == 0, done.stdout
    assert pptx_files(rotary_project) == [TEMPLATE]
    assert student_values(docs / TEMPLATE) == STUDENT
    assert "檢查全部通過" in (rotary_project / CHECKLIST).read_text("utf-8")


def test_missing_pptx_comes_from_the_teacher(rotary_project: Path) -> None:
    docs = rotary_project / "比賽文件"
    (docs / TEMPLATE).unlink()
    # PowerPoint 打開檔案時留下的，不是海報。
    (docs / f"~${TEMPLATE}").write_bytes(b"lock")

    assert_stops(rotary_project, "請向老師拿")


def test_two_pptx_files_stop(rotary_project: Path) -> None:
    make_template(rotary_project / "比賽文件" / DRAFT)

    assert_stops(rotary_project, "2 個 pptx", "「比賽文件」", "「草稿_」", "只留下")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"page": (29.7, 42.0)}, "29.7 × 42.0"),
        ({"slides": 2}, "有 2 頁"),
        ({"labels": {k: v for k, v in LABELS.items() if k != "4"}}, "編號「4」"),
        (
            {"labels": LABELS | {"研究題目": (6.6, 24.0, 16.66, 3.04)}},
            "標題「研究題目」",
        ),
        (
            {"boxes": BOXES | {"研究成果展示": (28.23, 48.24, 29.7, 20.0)}},
            "「研究成果展示」的格子",
        ),
    ],
)
def test_other_versions_are_not_changed(
    rotary_project: Path, change: dict[str, object], message: str
) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    make_template(path, **change)
    fill_student_fields(path)

    assert_stops(rotary_project, message, "向老師拿")


def test_broken_file_is_not_changed(rotary_project: Path) -> None:
    (rotary_project / "比賽文件" / TEMPLATE).write_bytes(b"not a pptx")

    assert_stops(rotary_project, "打不開")


@pytest.mark.skipif(sys.platform != "win32", reason="只有 Windows 會鎖住打開的檔案")
def test_open_file_is_not_changed(rotary_project: Path) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    before = path.read_bytes()
    # 內容不合時要改檔名，所以兩種情況都試。
    for text in (TEXTS["研究題目"], ""):
        (rotary_project / ROTARY / "文字/研究題目.md").write_text(text, "utf-8")
        with path.open("rb"):
            result = run(rotary_project, "make", "扶輪盃")
        assert result.returncode == 2
        assert "關掉 PowerPoint" in result.stderr
        assert pptx_files(rotary_project) == [TEMPLATE]
        assert path.read_bytes() == before
        assert not (rotary_project / CHECKLIST).exists()


def test_ungrouped_and_slightly_moved_shapes_are_accepted(
    rotary_project: Path,
) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    presentation = Presentation(path)
    tree = presentation.slides[0].shapes._spTree
    for group in list(presentation.slides[0].shapes):
        if group.name in ("標題 研究題目", "格子 研究題目"):
            left, top, width, height = group.left, group.top, group.width, group.height
            for shape in list(group.shapes):
                shape.left, shape.top = left + Cm(0.2), top
                shape.width, shape.height = width, height
                tree.append(shape._element)
            tree.remove(group._element)
        elif group.name == "標題 5":
            group.left += Cm(0.4)
    presentation.save(path)

    result = run(rotary_project, "make", "扶輪盃")

    assert result.returncode == 0, result.stderr


def test_text_changed_in_powerpoint_is_not_thrown_away(rotary_project: Path) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    assert run(rotary_project, "make", "扶輪盃").returncode == 0
    presentation = Presentation(path)
    (title,) = [
        s
        for s in presentation.slides[0].shapes
        if s.shape_type != 6 and text_of(s) == TEXTS["研究題目"]
    ]
    title.text_frame.text = f"{STUDENT['學校']}自己改的題目"
    presentation.save(path)

    assert_stops(rotary_project, "研究題目", "改過")


def test_our_shapes_inside_a_student_group_do_not_repeat(rotary_project: Path) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    assert run(rotary_project, "make", "扶輪盃").returncode == 0
    count = len(added(path))
    presentation = Presentation(path)
    shapes = presentation.slides[0].shapes
    ours = [s for s in shapes if s.shape_type != 6]
    shapes.add_group_shape(ours[:3])
    presentation.save(path)

    assert run(rotary_project, "make", "扶輪盃").returncode == 0

    assert len(added(path)) == count


# 再執行 make 時，每一個圖形會怎樣。情況的表格在 VC-594 的留言。


def change(path: Path) -> tuple[Pptx, Slide]:
    presentation = Presentation(path)
    return presentation, presentation.slides[0]


def make_twice_with(
    project: Path, edit: Callable[[Slide], None]
) -> tuple[list[str], list[str]]:
    """make，在 PowerPoint 裡改，再 make。回傳第二次以前和以後的層次。"""
    path = project / "比賽文件" / TEMPLATE
    assert run(project, "make", "扶輪盃").returncode == 0
    presentation, slide = change(path)
    edit(slide)
    presentation.save(path)
    before = layers(path)
    result = run(project, "make", "扶輪盃")
    assert result.returncode == 0, result.stdout + result.stderr
    return before, layers(path)


def add_student_shape(slide: Slide, name: str, like: BaseShape) -> BaseShape:
    """學生畫的長方形，蓋住 like 的位置，在最上面。"""
    place = (like.left, like.top, like.width, like.height)
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *place)
    shape.name = name
    return shape


def section_shapes() -> dict[str, str]:
    """小程式的每一個圖形在哪一個格子。"""
    return {
        **{name: name for name in TEXTS},
        **{name: "研究架構與方法" for name in ("架構圖", "架構圖說明")},
        **{f"成果圖{n}{end}": "研究成果展示" for n in "12" for end in ("", "說明")},
    }


def assert_all_visible(order: list[str]) -> None:
    for name, section in section_shapes().items():
        assert order.count(name) == 1, name
        assert order.index(name) > order.index(f"格子 {section}"), name


def test_shapes_that_nobody_changed_stay_where_they_are(rotary_project: Path) -> None:
    before, after = make_twice_with(rotary_project, lambda slide: None)

    assert_all_visible(after)
    assert after == before


@pytest.mark.parametrize("name", ["架構圖", "成果圖2", "研究題目"])
def test_shape_sent_to_back_is_visible_again(rotary_project: Path, name: str) -> None:
    def send_to_back(slide: Slide) -> None:
        slide.shapes._spTree.insert(2, ours(slide, name)._element)

    before, after = make_twice_with(rotary_project, send_to_back)

    assert before[0] == name
    assert_all_visible(after)


@pytest.mark.parametrize("is_grouped", [False, True])
def test_shape_sent_to_back_does_not_hide_a_sticker(
    rotary_project: Path, is_grouped: bool
) -> None:
    def send_to_back(slide: Slide) -> None:
        text = ours(slide, "研究題目")
        sticker = add_student_shape(slide, "貼紙", text)
        (box,) = [s for s in slide.shapes if s.name == "格子 研究題目"]
        box._element.addnext(sticker._element)
        if is_grouped:
            slide.shapes.add_group_shape([box, sticker])
        slide.shapes._spTree.insert(2, text._element)

    _, after = make_twice_with(rotary_project, send_to_back)

    assert_all_visible(after)
    assert after.index("貼紙") > after.index("研究題目")


@pytest.mark.parametrize("is_nested", [False, True])
def test_sticker_grouped_with_an_organizer_box_stays_above_ours(
    rotary_project: Path, is_nested: bool
) -> None:
    places = {}

    def group(slide: Slide) -> None:
        (box,) = [s for s in slide.shapes if s.name == "格子 研究成果展示"]
        base = add_student_shape(slide, "底色", ours(slide, "成果圖2"))
        sticker = add_student_shape(slide, "貼紙", ours(slide, "成果圖1"))
        places.update({s.name: (s.left, s.top, s.width) for s in (base, sticker)})
        grouped = slide.shapes.add_group_shape([base, box, sticker])
        if is_nested:
            top = add_student_shape(slide, "最上", ours(slide, "成果圖2"))
            slide.shapes.add_group_shape([grouped, top])

    _, after = make_twice_with(rotary_project, group)

    assert_all_visible(after)
    results = [n for n, s in section_shapes().items() if s == "研究成果展示"]
    assert after.index("底色") < after.index("格子 研究成果展示")
    for sticker in ("貼紙", "最上") if is_nested else ("貼紙",):
        assert after.index(sticker) > max(after.index(name) for name in results)
    slide = Presentation(rotary_project / "比賽文件" / TEMPLATE).slides[0]
    found = {
        s.name: (s.left, s.top, s.width)
        for s in leaves(slide.shapes)
        if s.name in places
    }
    assert found == places
    ids = [s.shape_id for s in slide.shapes]
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("name", ["研究題目", "架構圖", "成果圖2說明"])
def test_our_shape_grouped_with_an_organizer_box(
    rotary_project: Path, name: str
) -> None:
    box_name = f"格子 {section_shapes()[name]}"

    def group(slide: Slide) -> None:
        (box,) = [s for s in slide.shapes if s.name == box_name]
        slide.shapes.add_group_shape([box, ours(slide, name)])

    _, after = make_twice_with(rotary_project, group)

    assert_all_visible(after)


@pytest.mark.parametrize("name", ["研究題目", "研究成果展示"])
def test_student_shape_behind_one_text_stays_behind_it(
    rotary_project: Path, name: str
) -> None:
    def put_behind(slide: Slide) -> None:
        text = ours(slide, name)
        text._element.addprevious(add_student_shape(slide, "底色", text)._element)

    before, after = make_twice_with(rotary_project, put_behind)

    assert after == before
    assert_all_visible(after)
    assert after.index("底色") == after.index(name) - 1


def test_student_shape_above_one_picture_stays_above_it(rotary_project: Path) -> None:
    def put_above(slide: Slide) -> None:
        picture = ours(slide, "架構圖")
        picture._element.addnext(add_student_shape(slide, "貼紙", picture)._element)

    before, after = make_twice_with(rotary_project, put_above)

    assert after == before
    assert after.index("貼紙") == after.index("架構圖") + 1


def test_student_shapes_in_a_group_with_ours_stay(rotary_project: Path) -> None:
    places = {}

    def group(slide: Slide) -> None:
        text = ours(slide, "研究題目")
        below = add_student_shape(slide, "底色", text)
        above = add_student_shape(slide, "貼紙", text)
        places.update({s.name: (s.left, s.top, s.width) for s in (below, above)})
        slide.shapes.add_group_shape([below, text, above]).name = "學生的群組"

    before, after = make_twice_with(rotary_project, group)

    assert after == before
    assert_all_visible(after)
    slide = Presentation(rotary_project / "比賽文件" / TEMPLATE).slides[0]
    # 群組裡面和外面的座標還是一樣，所以學生的圖形沒有移動。
    for shape in slide.shapes:
        if shape.shape_type == 6 and shape.name == "學生的群組":
            inside = shape._element.grpSpPr.xfrm
            assert (inside.off.x, inside.ext.cx) == (inside.chOff.x, inside.chExt.cx)
    found = {
        s.name: (s.left, s.top, s.width)
        for s in leaves(slide.shapes)
        if s.name in places
    }
    assert found == places
    ids = [s.shape_id for s in slide.shapes]
    assert len(ids) == len(set(ids))


def test_student_shapes_between_ours_in_nested_groups_stay(
    rotary_project: Path,
) -> None:
    def group(slide: Slide) -> None:
        text, picture = ours(slide, "研究題目"), ours(slide, "架構圖")
        low, middle, high = (
            add_student_shape(slide, name, text) for name in ("下面", "中間", "上面")
        )
        inner = slide.shapes.add_group_shape([low, text, middle, picture, high])
        slide.shapes.add_group_shape([inner, add_student_shape(slide, "最上", text)])

    before, after = make_twice_with(rotary_project, group)

    assert after == before
    assert_all_visible(after)


def test_moved_and_resized_shapes_go_back(rotary_project: Path) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE

    def places() -> dict[str, tuple[int, ...]]:
        slide = Presentation(path).slides[0]
        return {
            short_name(s): (s.left, s.top, s.width, s.height)
            for s in slide.shapes
            if short_name(s) in section_shapes()
        }

    first = {}

    def move(slide: Slide) -> None:
        first.update(places())
        ours(slide, "研究題目").left += Cm(9)
        picture = ours(slide, "架構圖")
        picture.width, picture.height = picture.width // 2, picture.height // 2

    before, after = make_twice_with(rotary_project, move)

    assert places() == first
    assert after == before


def test_box_grouped_with_a_second_sticker_stays_below_ours(
    rotary_project: Path,
) -> None:
    def group_with(name: str) -> Callable[[Slide], None]:
        def group(slide: Slide) -> None:
            (box,) = [
                s
                for s in slide.shapes
                if s.shape_type == 6
                and any(leaf.name == "主辦的底" for leaf in leaves([s]))
                and (s.left, s.top) == tuple(Cm(n) for n in BOXES["研究題目"][:2])
            ]
            sticker = add_student_shape(slide, name, ours(slide, "研究題目"))
            slide.shapes.add_group_shape([box, sticker])

        return group

    make_twice_with(rotary_project, group_with("貼紙一"))
    _, after = make_twice_with(rotary_project, group_with("貼紙二"))

    assert_all_visible(after)
    assert after.index("貼紙二") > after.index("研究題目")


def test_student_rectangle_as_big_as_the_box_is_not_the_box(
    rotary_project: Path,
) -> None:
    def group(slide: Slide) -> None:
        (box,) = [s for s in slide.shapes if s.name == "格子 研究題目"]
        base = add_student_shape(slide, "底色", box)
        sticker = add_student_shape(slide, "貼紙", ours(slide, "研究題目"))
        slide.shapes.add_group_shape([base, box, sticker])

    _, after = make_twice_with(rotary_project, group)

    assert_all_visible(after)
    assert after.index("貼紙") > after.index("研究題目")


def test_format_changed_in_powerpoint_is_reset(rotary_project: Path) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    names = ("研究題目", "架構圖")

    def looks() -> list[bytes]:
        slide = Presentation(path).slides[0]
        return [
            etree.tostring(ours(slide, name)._element.find(qn("p:spPr")))
            for name in names
        ]

    first = []

    def change_format(slide: Slide) -> None:
        first.extend(looks())
        for name in names:
            shape = ours(slide, name)
            shape.rotation = 30
            shape.line.color.rgb = RGBColor(255, 0, 0)
            shape._element.find(f".//{qn('p:cNvPr')}").set("hidden", "1")

    before, after = make_twice_with(rotary_project, change_format)

    assert after == before
    assert looks() == first
    slide = Presentation(path).slides[0]
    for name in names:
        properties = ours(slide, name)._element.find(f".//{qn('p:cNvPr')}")
        assert properties.get("hidden") is None


def test_deleted_shapes_come_back(rotary_project: Path) -> None:
    def delete(slide: Slide) -> None:
        add_student_shape(slide, "貼紙", ours(slide, "成果圖1"))
        for name in ("研究題目", "成果圖1"):
            element = ours(slide, name)._element
            element.getparent().remove(element)

    _, after = make_twice_with(rotary_project, delete)

    assert_all_visible(after)
    assert after[-1] == "貼紙"


def test_all_deleted_shapes_come_back(rotary_project: Path) -> None:
    def delete(slide: Slide) -> None:
        for name in section_shapes():
            element = ours(slide, name)._element
            element.getparent().remove(element)

    _, after = make_twice_with(rotary_project, delete)

    assert_all_visible(after)


REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
COMPATIBILITY = "http://schemas.openxmlformats.org/markup-compatibility/2006"


def wrap(element: etree._Element) -> None:
    """和 PowerPoint 存有方程式的文字方塊一樣：新格式一份，給舊版看的一份。"""
    wrapper = etree.Element(
        f"{{{COMPATIBILITY}}}AlternateContent", nsmap={"mc": COMPATIBILITY}
    )
    element.addprevious(wrapper)
    math = "http://schemas.microsoft.com/office/drawing/2010/main"
    choice = etree.SubElement(
        wrapper, f"{{{COMPATIBILITY}}}Choice", nsmap={"a14": math}
    )
    choice.set("Requires", "a14")
    fallback = etree.SubElement(wrapper, f"{{{COMPATIBILITY}}}Fallback")
    fallback.append(deepcopy(element))
    choice.append(element)


@pytest.mark.parametrize("is_grouped", [False, True])
def test_text_with_an_equation_is_not_written_twice(
    rotary_project: Path, is_grouped: bool
) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    assert run(rotary_project, "make", "扶輪盃").returncode == 0
    presentation, slide = change(path)
    text = ours(slide, "研究架構與方法")
    text.text_frame.text = STUDENT["組員"]
    if is_grouped:
        sticker = add_student_shape(slide, "貼紙", text)
        slide.shapes.add_group_shape([text, sticker])
    wrap(text._element)
    presentation.save(path)

    assert_stops(rotary_project, "改過：研究架構與方法。", "刪掉那個文字方塊")


def test_wrapped_copy_stops(rotary_project: Path) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    assert run(rotary_project, "make", "扶輪盃").returncode == 0
    presentation, slide = change(path)
    copied = deepcopy(ours(slide, "研究題目")._element)
    slide.shapes._spTree.append(copied)
    wrap(copied)
    presentation.save(path)

    assert_stops(rotary_project, "複本：研究題目。")


@pytest.mark.parametrize("name", ["研究題目", "成果圖1說明", "架構圖"])
def test_copy_made_in_powerpoint_stops(rotary_project: Path, name: str) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    assert run(rotary_project, "make", "扶輪盃").returncode == 0
    presentation, slide = change(path)
    original = ours(slide, name)._element
    copied = deepcopy(original)
    slide.shapes._spTree.append(copied)
    if name == "研究題目":
        slide.shapes[-1].text_frame.text = STUDENT["組員"]
    presentation.save(path)

    assert_stops(rotary_project, f"複本：{name}。", "刪掉", "新的文字方塊")

    presentation, slide = change(path)
    slide.shapes._spTree.remove(slide.shapes[-1]._element)
    presentation.save(path)
    assert run(rotary_project, "make", "扶輪盃").returncode == 0


def change_image(
    shape: BaseShape, change: Callable[[Image.Image], Image.Image]
) -> None:
    """換掉 pptx 裡的圖片檔，圖形的名稱不變，和「變更圖片」一樣。"""
    part = shape.part.related_part(shape._element.blip_rId)
    with Image.open(io.BytesIO(part.blob)) as opened:
        image = change(opened.convert("RGB"))
    content = io.BytesIO()
    image.save(content, "JPEG", quality=40)
    part._blob = content.getvalue()


@pytest.mark.parametrize("name", ["架構圖", "成果圖1", "成果圖2"])
def test_picture_changed_in_powerpoint_is_not_thrown_away(
    rotary_project: Path, name: str
) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    assert run(rotary_project, "make", "扶輪盃").returncode == 0
    presentation, slide = change(path)
    change_image(ours(slide, name), lambda old: Image.new("RGB", old.size, "teal"))
    presentation.save(path)

    assert_stops(
        rotary_project, f"換過或裁切過：{name}。", "比賽文件/圖片", "圖片說明.md"
    )

    presentation, slide = change(path)
    element = ours(slide, name)._element
    element.getparent().remove(element)
    presentation.save(path)
    assert run(rotary_project, "make", "扶輪盃").returncode == 0
    assert_all_visible(layers(path))


@pytest.mark.parametrize("content_type", ["image/webp", "image/jpeg"])
def test_picture_that_cannot_be_read_counts_as_changed(
    rotary_project: Path, content_type: str
) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    assert run(rotary_project, "make", "扶輪盃").returncode == 0
    presentation, slide = change(path)
    picture = ours(slide, "架構圖")._element
    package = presentation.part.package
    name = package.next_image_partname("webp")
    part = Part(name, content_type, package, b"not a picture")
    picture.find(f".//{qn('a:blip')}").set(
        qn("r:embed"), slide.part.relate_to(part, f"{REL}/image")
    )
    presentation.save(path)

    assert_stops(rotary_project, "換過或裁切過：架構圖。")


def test_small_part_of_a_screenshot_changed_is_found(rotary_project: Path) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    assert run(rotary_project, "make", "扶輪盃").returncode == 0

    def draw(old: Image.Image) -> Image.Image:
        width, height = old.size
        old.paste("black", (width // 3, height // 3, width // 2, height * 2 // 5))
        return old

    presentation, slide = change(path)
    change_image(ours(slide, "成果圖1"), draw)
    presentation.save(path)

    assert_stops(rotary_project, "換過或裁切過：成果圖1。")


def test_picture_cropped_in_powerpoint_is_not_thrown_away(rotary_project: Path) -> None:
    path = rotary_project / "比賽文件" / TEMPLATE
    assert run(rotary_project, "make", "扶輪盃").returncode == 0
    presentation, slide = change(path)
    ours(slide, "架構圖").crop_left = 0.1
    presentation.save(path)

    assert_stops(rotary_project, "換過或裁切過：架構圖。")


def test_pictures_compressed_by_powerpoint_are_not_a_change(
    rotary_project: Path,
) -> None:
    def compress(slide: Slide) -> None:
        for name in ("架構圖", "成果圖1", "成果圖2"):
            change_image(
                ours(slide, name),
                lambda old: old.resize((old.width * 2 // 5, old.height * 2 // 5)),
            )

    _, after = make_twice_with(rotary_project, compress)

    assert_all_visible(after)


SECRET = "海風高中第七組"


def test_messages_do_not_have_the_file_name(rotary_project: Path) -> None:
    docs = rotary_project / "比賽文件"
    path = docs / f"{SECRET}.pptx"
    (docs / TEMPLATE).rename(path)
    title = rotary_project / ROTARY / "文字/研究題目.md"

    def messages(command: str, code: int) -> str:
        result = run(rotary_project, command, "扶輪盃")
        assert result.returncode == code, result.stdout + result.stderr
        assert SECRET not in result.stdout + result.stderr
        return result.stdout + result.stderr

    messages("check", 0)
    done = messages("make", 0)
    assert "「比賽文件」" in done and "「草稿_」" not in done
    title.write_text("還沒確認", "utf-8")
    assert "檔名的開頭是「草稿_」" in messages("make", 1)
    assert SECRET not in (rotary_project / CHECKLIST).read_text("utf-8")
    (docs / f"草稿_{SECRET}.pptx").rename(path)
    make_template(docs / f"{SECRET}2.pptx")
    messages("make", 2)
    (docs / f"{SECRET}2.pptx").unlink()
    path.write_bytes(b"broken")
    messages("make", 2)
    path.unlink()
    messages("make", 2)


@pytest.mark.skipif(sys.platform != "win32", reason="只有 Windows 會鎖住打開的檔案")
def test_unreadable_pptx_does_not_print_the_file_name(rotary_project: Path) -> None:
    import _winapi

    path = str(rotary_project / "比賽文件" / TEMPLATE)
    read, open_existing = 0x80000000, 3
    handle = _winapi.CreateFile(path, read, 0, 0, open_existing, 0, 0)
    try:
        results = [run(rotary_project, c, "扶輪盃") for c in ("make", "check")]
    finally:
        _winapi.CloseHandle(handle)

    for result in results:
        assert result.returncode == 2
        assert "不能讀或寫「比賽文件」裡的 pptx" in result.stderr
        assert Path(TEMPLATE).stem not in result.stdout + result.stderr


def test_file_saved_during_the_run_is_kept(rotary_project: Path) -> None:
    docs = rotary_project / "比賽文件"
    path = docs / TEMPLATE
    student = path.read_bytes() + b"\0"
    done = threading.Event()

    def save_in_powerpoint() -> None:
        while not (docs / "小程式暫存.pptx").exists() and not done.is_set():
            time.sleep(0.001)
        path.write_bytes(student)

    thread = threading.Thread(target=save_in_powerpoint)
    thread.start()
    result = run(rotary_project, "make", "扶輪盃")
    done.set()
    thread.join()

    assert result.returncode == 2, result.stdout
    assert "剛好被存過" in result.stderr
    assert path.read_bytes() == student
    assert pptx_files(rotary_project) == [TEMPLATE]


def test_both_competitions_share_one_folder(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    docs = tmp_path / "比賽文件"
    first = run(tmp_path, "init", "扶輪盃")
    assert first.returncode == 0, first.stderr
    assert not (docs / "名字檔.txt").exists()
    assert not (docs / "育秀盃").exists()
    assert not (docs / "扶輪盃/產生的檔案").exists()
    assert "120～180 字" in (docs / "扶輪盃/文字/研究動機與目的.md").read_text("utf-8")
    (docs / "進度.md").write_text("比賽：育秀盃、扶輪盃\n", "utf-8")

    second = run(tmp_path, "init", "育秀盃")

    assert second.returncode == 0, second.stderr
    assert "扶輪盃" not in second.stdout
    assert (docs / "進度.md").read_text("utf-8") == "比賽：育秀盃、扶輪盃\n"
    assert (docs / "名字檔.txt").is_file()
    assert "檔案都已經有了" in run(tmp_path, "init", "扶輪盃").stdout
    for name in (TEMPLATE, DRAFT, "海報.PPTX", "小程式暫存.pptx"):
        ignored = subprocess.run(
            ["git", "check-ignore", "-q", f"比賽文件/{name}"], cwd=tmp_path, check=False
        )
        assert ignored.returncode == 0, name
