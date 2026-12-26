"""扶輪盃的測試資料：執行時才做的小 pptx，和虛構的作品。

小 pptx 只有主辦範本的標題、編號和格子的位置，沒有主辦的圖片和其他內容。
"""

from collections.abc import Iterator
from pathlib import Path

from helpers import draw_picture, run
from pptx import Presentation
from pptx.shapes.base import BaseShape
from pptx.shapes.group import GroupShape
from pptx.slide import Slide
from pptx.util import Cm

ROTARY = "比賽文件/扶輪盃"
CHECKLIST = f"{ROTARY}/最後的清單.md"
TEMPLATE = "老師給的海報.pptx"
DRAFT = f"草稿_{TEMPLATE}"
PAGE = (59.37, 84.10)
SCALE = 4 / 3  # 範本的群組裡面，座標比外面大

OURS = "比賽文件小程式："

Rect = tuple[float, float, float, float]  # 左、上、寬、高，公分

BOXES: dict[str, Rect] = {
    "研究題目": (1.82, 19.67, 25.11, 10.92),
    "研究動機與目的": (1.82, 31.79, 25.11, 20.32),
    "研究架構與方法": (28.23, 19.67, 29.70, 27.49),
    "研究創新亮點": (1.82, 53.29, 25.10, 23.28),
    "研究成果展示": (28.23, 48.24, 29.70, 28.33),
}
LABELS: dict[str, Rect] = {
    "1": (3.10, 20.73, 2.60, 2.59),
    "研究題目": (6.60, 20.50, 16.66, 3.04),
    "2": (3.10, 32.84, 2.60, 2.59),
    "研究動機與目的": (6.60, 32.61, 16.77, 3.04),
    "3": (29.51, 20.73, 2.60, 2.59),
    "研究架構與方法": (33.01, 20.50, 17.28, 3.04),
    "4": (3.10, 54.34, 2.60, 2.59),
    "研究創新亮點": (6.60, 54.12, 17.39, 3.04),
    "5": (29.51, 49.29, 2.60, 2.59),
    "研究成果展示": (33.01, 49.07, 16.83, 3.04),
    "組別": (29.47, 7.71, 5.19, 2.59),
    "學校": (41.65, 7.71, 5.19, 2.59),
    "組員": (29.47, 11.53, 5.19, 2.59),
}
VALUES: dict[str, Rect] = {
    "組別": (35.21, 7.68, 5.72, 2.64),
    "學校": (47.38, 7.68, 8.35, 2.64),
    "組員": (35.21, 11.51, 21.34, 5.68),
}
STUDENT = {"組別": "虛構第七組", "學校": "海風高級中學", "組員": "林小樹、陳小石"}

TEXTS = {
    "研究題目": "拍照找回圖書館放錯的書",
    "研究動機與目的": "動" * 150,
    "研究架構與方法": "架" * 120,
    "研究創新亮點": "1. 拍一次就能找到放錯的書\n2. 不用買新的感應設備\n3. 預計加入語音找書",
    "研究成果展示": "目前可以認出書背上的編號，尚未測試。",
}
PICTURES = """\
## 架構圖
檔案：架構圖.png
說明：照片送到伺服器再比對

## 成果圖1
檔案：拍照畫面.png
說明：拍下書背的畫面
示意圖：否

## 成果圖2
檔案：地圖畫面.png
說明：書架位置的畫面
示意圖：是
"""
CONFIRM_ALL = [*TEXTS, "圖片說明"]


PARTS = ("主辦的底", "主辦的字")  # 主辦群組裡的圖形


def add_group(slide: Slide, name: str, rect: Rect, text: str | None) -> GroupShape:
    left, top, width, height = rect
    group = slide.shapes.add_group_shape()
    group.name = name
    size = (Cm(width * SCALE), Cm(height * SCALE))
    # 主辦的底是手繪多邊形，和學生畫的長方形不同。
    outline = group.shapes.build_freeform(0, 0)
    outline.add_line_segments([(size[0], 0), size, (0, size[1])])
    outline.convert_to_shape().name = PARTS[0]
    if text is not None:
        label = group.shapes.add_textbox(0, 0, *size)
        label.name, label.text_frame.text = PARTS[1], text
    transform = group._element.grpSpPr.get_or_add_xfrm()
    transform.off.x, transform.off.y = Cm(left), Cm(top)
    transform.ext.cx, transform.ext.cy = Cm(width), Cm(height)
    transform.chOff.x, transform.chOff.y = 0, 0
    transform.chExt.cx, transform.chExt.cy = size
    return group


def make_template(
    path: Path,
    *,
    page: tuple[float, float] = PAGE,
    slides: int = 1,
    labels: dict[str, Rect] | None = None,
    boxes: dict[str, Rect] | None = None,
) -> None:
    presentation = Presentation()
    presentation.slide_width, presentation.slide_height = Cm(page[0]), Cm(page[1])
    for _ in range(slides):
        slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        for name, rect in (boxes or BOXES).items():
            add_group(slide, f"格子 {name}", rect, None)
        for name, rect in (labels or LABELS).items():
            add_group(slide, f"標題 {name}", rect, name)
        for name, rect in VALUES.items():
            add_group(slide, f"內容 {name}", rect, None)
    presentation.save(path)


def fill_student_fields(path: Path) -> None:
    """學生在 PowerPoint 把字打進主辦的格子。"""
    presentation = Presentation(path)
    for shape in presentation.slides[0].shapes:
        if name := STUDENT.get(shape.name.removeprefix("內容 ")):
            shape.shapes[0].text_frame.text = name
    presentation.save(path)


def confirm(project: Path, *names: str) -> None:
    result = run(project, "check", "扶輪盃", "--confirm", *names)
    assert result.returncode == 0, result.stdout + result.stderr


def write_text(project: Path, name: str, text: str) -> None:
    (project / ROTARY / f"文字/{name}.md").write_text(text, "utf-8")
    confirm(project, name)


def make_rotary_project(project: Path) -> None:
    """虛構的完整作品，而且老師的 pptx 已經放好。"""
    project.mkdir(exist_ok=True)
    assert run(project, "init", "扶輪盃").returncode == 0
    for name, text in TEXTS.items():
        (project / ROTARY / f"文字/{name}.md").write_text(text, "utf-8")
    (project / ROTARY / "圖片說明.md").write_text(PICTURES, "utf-8")
    pictures = project / "比賽文件/圖片"
    draw_picture(pictures / "架構圖.png", (1600, 700), "#7aa6c2")
    draw_picture(pictures / "拍照畫面.png", (900, 1600), "#e2a15b")
    draw_picture(pictures / "地圖畫面.png", (1600, 1000), "#79b791")
    confirm(project, *CONFIRM_ALL)
    make_template(project / "比賽文件" / TEMPLATE)


def added(path: Path) -> list[BaseShape]:
    """小程式加的圖形。測試的範本只有群組。"""
    return [s for s in Presentation(path).slides[0].shapes if s.shape_type != 6]


def leaves(shapes: object) -> Iterator[BaseShape]:
    """每一個圖形，從最下面到最上面，也包含群組裡面的，不含群組自己。"""
    for shape in shapes:
        if shape.shape_type == 6:
            yield from leaves(shape.shapes)
        else:
            yield shape


def ours(slide: Slide, name: str) -> BaseShape:
    """小程式加的那一個圖形。名稱的開頭寫在 folder-format.md。"""
    (found,) = [s for s in leaves(slide.shapes) if short_name(s) == name]
    return found


def short_name(shape: BaseShape) -> str:
    """小程式的圖形只留名稱，例如「架構圖」，不含後面的記號。"""
    if shape.name.startswith(OURS):
        return shape.name.removeprefix(OURS).split(" ")[0]
    return shape.name


def layers(path: Path) -> list[str]:
    """圖形的名稱，從最下面到最上面。主辦的圖形用群組的名稱。"""
    found = []
    for shape in leaves(Presentation(path).slides[0].shapes):
        group = shape._element.getparent().find("{*}nvGrpSpPr/{*}cNvPr").get("name")
        is_organizer = group.startswith(("格子 ", "標題 ", "內容 "))
        name = group if is_organizer and shape.name in PARTS else short_name(shape)
        if not found or found[-1] != name:
            found.append(name)
    return found


def text_of(shape: BaseShape) -> str:
    return shape.text_frame.text if shape.has_text_frame else ""


def pptx_files(project: Path) -> list[str]:
    return sorted(path.name for path in (project / "比賽文件").glob("*.pptx"))


def student_values(path: Path) -> dict[str, str]:
    return {
        shape.name.removeprefix("內容 "): text_of(shape.shapes[0])
        for shape in Presentation(path).slides[0].shapes
        if shape.name.startswith("內容 ")
    }
