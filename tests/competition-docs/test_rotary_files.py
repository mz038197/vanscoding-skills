"""扶輪盃的 pptx 是學生的檔案：不弄丟學生填的內容，不對的檔案不動。"""

import io
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from helpers import run
from PIL import Image
from pptx import Presentation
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
    make_template,
    pptx_files,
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

    assert_stops(rotary_project, "2 個 pptx", TEMPLATE, DRAFT, "只留下")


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
