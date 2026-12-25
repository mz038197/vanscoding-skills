"""把扶輪盃的內容填進主辦的 pptx。"""

import shutil
from pathlib import Path

import pytest
from helpers import run
from pptx import Presentation
from pptx.shapes.base import BaseShape
from rotary_helpers import BOXES, LABELS, TEMPLATE, TEXTS, make_rotary_project

GAP = 0.05  # 公分，四捨五入的誤差


@pytest.fixture(scope="session")
def rotary_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    project = tmp_path_factory.mktemp("rotary") / "專案"
    make_rotary_project(project)
    return project


@pytest.fixture
def project(rotary_template: Path, tmp_path: Path) -> Path:
    copy = tmp_path / "我的專案"
    shutil.copytree(rotary_template, copy)
    return copy


def rect(shape: BaseShape) -> tuple[float, float, float, float]:
    """左、上、右、下，公分。"""
    return (
        shape.left.cm,
        shape.top.cm,
        (shape.left + shape.width).cm,
        (shape.top + shape.height).cm,
    )


def in_section(shape: BaseShape, title: str) -> bool:
    """整個圖形在格子裡，而且在標題的下面。"""
    left, top, right, bottom = rect(shape)
    x, y, width, height = BOXES[title]
    heading = LABELS[title][1] + LABELS[title][3]
    return (
        left >= x - GAP
        and top >= heading - GAP
        and right <= x + width + GAP
        and bottom <= y + height + GAP
    )


def added(path: Path) -> list[BaseShape]:
    """小程式加的圖形。測試的範本只有群組。"""
    return [s for s in Presentation(path).slides[0].shapes if s.shape_type != 6]


def text_of(shape: BaseShape) -> str:
    return shape.text_frame.text if shape.has_text_frame else ""


def pptx_files(project: Path) -> list[str]:
    return sorted(path.name for path in (project / "比賽文件").glob("*.pptx"))


def test_every_field_goes_into_its_own_section(project: Path) -> None:
    result = run(project, "make", "扶輪盃")

    assert result.returncode == 0, result.stdout + result.stderr
    assert pptx_files(project) == [TEMPLATE]
    shapes = added(project / "比賽文件" / TEMPLATE)
    for title, text in TEXTS.items():
        first_line = text.splitlines()[0].removeprefix("1. ")
        found = [shape for shape in shapes if first_line in text_of(shape)]
        assert len(found) == 1, title
        assert in_section(found[0], title)
    pictures = [shape for shape in shapes if shape.shape_type == 13]
    assert len(pictures) == 3
    assert sum(in_section(p, "研究架構與方法") for p in pictures) == 1
    assert sum(in_section(p, "研究成果展示") for p in pictures) == 2
    assert all(any(in_section(s, title) for title in BOXES) for s in shapes)
