"""主辦的扶輪盃 pptx：找到它、確認版本、填內容，再安全地存回同一個檔案。

學生會在同一個檔案填組別、學校和組員，所以這裡只動小程式自己加的圖形。
訊息不印出 pptx 裡的文字。
"""

import hashlib
import io
import re
import sys
import zipfile
from collections.abc import Iterator
from pathlib import Path

from lxml import etree
from markup import BOLD, Block
from names import Names
from picture_files import Picture
from pictures import MOCK_MARK, open_flat, to_jpeg
from PIL import Image, ImageOps
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.exc import PythonPptxError
from pptx.oxml.ns import qn
from pptx.shapes.base import BaseShape
from pptx.text.text import _Paragraph
from pptx.util import Cm, Pt
from rotary_layout import (
    CM_PER_PT,
    LIST_INDENT,
    PAGE,
    SECTIONS,
    STUDENT_LABELS,
    TOLERANCE,
    Item,
    PictureItem,
    Rect,
    TextItem,
)
from workspace import FOLDER_NAME, Stop, Workspace

DRAFT = "草稿_"
# 副檔名也是 .pptx，中途停下來時才不會進 git。
TEMPORARY = "小程式暫存.pptx"
# 小程式加的圖形都用這個開頭，後面是名稱和內容的指紋。
OURS = "比賽文件小程式："

FONT = "Microsoft JhengHei"
COLOR = RGBColor(0x1A, 0x12, 0x40)
# 主辦的格子裡有淡色的插圖，所以圖片說明的下面墊一層白色。
CAPTION_BACKGROUND = "80000"
# 圖片的像素：A1 海報用 150～300dpi。
PIXELS_PER_CM = (60, 118)
PICTURE_BYTES = 3_000_000
MARK_WIDTH = 5.0  # 公分
MARK_SHARE = 0.6  # 「示意圖」最多佔圖片寬和高的多少
PAGE_TOLERANCE = 0.3


class RotaryFile:
    """「比賽文件」裡的那一個 pptx，已經確認是認得的版本。"""

    def __init__(self, workspace: Workspace, names: Names) -> None:
        self.path = _find(workspace.root, names)
        self._original = self.path.read_bytes()
        try:
            self._presentation = Presentation(io.BytesIO(self._original))
            reason = _version_problem(self._presentation)
        except (
            PythonPptxError,
            zipfile.BadZipFile,
            etree.LxmlError,
            KeyError,
            ValueError,
            AttributeError,
        ):
            raise Stop(
                "打不開「比賽文件」裡的 pptx，檔案可能壞了，或不是 PowerPoint 的檔案。\n"
                "沒有改任何檔案。請用 PowerPoint 打開看看；打不開就向老師再拿一次。"
            ) from None
        if reason:
            raise Stop(
                f"「{FOLDER_NAME}」裡的 pptx 和小程式認得的版本不一樣：{reason}\n"
                "沒有改任何檔案。如果移動或改過主辦的標題和格子，先在 PowerPoint 改回來。"
                "沒有改過就向老師拿正確的版本。"
            )
        self._slide = self._presentation.slides[0]
        if edited := self._edited():
            raise Stop(
                f"小程式填的文字在 PowerPoint 裡改過：{'、'.join(edited)}。\n"
                f"沒有改任何檔案，因為重新產生會蓋掉改過的字。\n"
                f"要留下改過的字：先寫進「{FOLDER_NAME}/扶輪盃」裡的檔案，再請學生確認。\n"
                "然後在 PowerPoint 刪掉那個文字方塊、存檔、關掉，再執行一次。"
            )

    def fill(self, items: list[Item]) -> None:
        """拿掉小程式上次加的圖形，再加新的。其他的圖形都不動。"""
        tree = self._slide.shapes._spTree
        position = None
        old = [
            shape._element for shape, _ in _walk(self._slide.shapes) if _is_ours(shape)
        ]
        for element in old:
            top = element
            while top.getparent() is not tree:
                top = top.getparent()
            place = tree.index(top)
            position = place if position is None else min(position, place)
            element.getparent().remove(element)
        self._drop_pictures(old)
        for item in items:
            if isinstance(item, PictureItem):
                shape = self._add_picture(item)
            else:
                shape = self._add_text(item)
            if position is None:
                continue
            # 放在原本的那一層，學生疊在上面的圖形才不會被蓋住。
            tree.remove(shape._element)
            tree.insert(position, shape._element)
            position += 1

    def save(self, is_draft: bool) -> Path:
        """存回同一個檔案。草稿的檔名前面有「草稿_」。失敗時檔案和檔名都不變。"""
        folder = self.path.parent
        target = folder / ((DRAFT if is_draft else "") + _base_name(self.path))
        temporary = folder / TEMPORARY
        lock = folder / f"~${self.path.name}"
        try:
            # Mac 的 PowerPoint 不鎖檔案，只留下「~$」開頭的檔案。
            if sys.platform != "win32" and lock.exists():
                raise PermissionError
            self._presentation.save(temporary)
            if _version_problem(Presentation(temporary)):
                raise Stop("產生的 pptx 不對，所以沒有改你的檔案。請告訴老師。")
            if self.path.read_bytes() != self._original:
                raise Stop(
                    "產生的時候，pptx 剛好被存過。沒有改任何檔案。\n"
                    "請先關掉 PowerPoint，再執行一次。"
                )
            if target != self.path:
                self.path.rename(target)
            try:
                temporary.replace(target)
            except OSError:
                if target != self.path:
                    target.rename(self.path)
                raise
        except PermissionError:
            raise Stop(
                "不能寫入 pptx，因為 PowerPoint 或其他程式正在使用它。沒有改任何檔案。\n"
                "請先存檔並關掉 PowerPoint，再執行一次。"
                "還是不行時，看檔案是不是設成「唯讀」。"
            ) from None
        finally:
            temporary.unlink(missing_ok=True)
        return target

    def _edited(self) -> list[str]:
        """小程式加的文字方塊，內容和加的時候不一樣的。"""
        edited = []
        for shape, _ in _walk(self._slide.shapes):
            if _is_ours(shape) and shape.has_text_frame:
                name, _, mark = shape.name.removeprefix(OURS).rpartition(" ")
                if mark != _fingerprint(shape.text_frame.text):
                    edited.append(name)
        return list(dict.fromkeys(edited))

    def _drop_pictures(self, removed: list[etree._Element]) -> None:
        """拿掉沒有用到的圖片檔，不然每次產生時檔案都會變大。"""
        still_used = _relationships(self._slide._element)
        for element in removed:
            for relationship in _relationships(element) - still_used:
                if relationship in self._slide.part.rels:
                    self._slide.part.rels.pop(relationship)

    def _add_text(self, item: TextItem) -> BaseShape:
        box = self._slide.shapes.add_textbox(*_emu(item.rect))
        frame = box.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = 0
        frame.margin_top = frame.margin_bottom = 0
        frame.vertical_anchor = MSO_ANCHOR.MIDDLE if item.is_middle else MSO_ANCHOR.TOP
        if item.is_centered:
            box.fill.solid()
            box.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            white = box._element.spPr.find(f".//{qn('a:srgbClr')}")
            etree.SubElement(white, qn("a:alpha")).set("val", CAPTION_BACKGROUND)
        for number, block in enumerate(item.blocks):
            paragraph = frame.add_paragraph() if number else frame.paragraphs[0]
            _write_block(paragraph, block, item, number == len(item.blocks) - 1)
        box.name = f"{OURS}{item.name} {_fingerprint(frame.text)}"
        return box

    def _add_picture(self, item: PictureItem) -> BaseShape:
        content = _picture_content(item.picture, item.rect)
        shape = self._slide.shapes.add_picture(io.BytesIO(content), *_emu(item.rect))
        shape.name = f"{OURS}{item.name}"
        shape._element.nvPicPr.cNvPr.set("descr", item.picture.caption)
        return shape


def _find(folder: Path, names: Names) -> Path:
    found = sorted(
        path
        for path in folder.iterdir()
        if path.suffix.lower() == ".pptx"
        and not path.name.startswith("~$")
        and path.name != TEMPORARY
        and path.is_file()
    )
    if not found:
        raise Stop(
            f"「{FOLDER_NAME}」裡沒有扶輪盃的 pptx。\n"
            f"請向老師拿，再直接放進「{FOLDER_NAME}」，不要放進裡面的資料夾。"
        )
    if len(found) > 1:
        listed = "\n".join(f"  {names.quote(path.name)}" for path in found)
        raise Stop(
            f"「{FOLDER_NAME}」裡有 {len(found)} 個 pptx，不知道要填哪一個：\n{listed}\n"
            "沒有改任何檔案。只留下填了組別、學校和組員的那一個，"
            "其他的移到別的資料夾，再執行一次。"
        )
    return found[0]


def _base_name(path: Path) -> str:
    name = path.name
    while name.startswith(DRAFT):
        name = name.removeprefix(DRAFT)
    return name


def _is_ours(shape: BaseShape) -> bool:
    return shape.name.startswith(OURS)


def _fingerprint(text: str) -> str:
    """不算空白，因為 PowerPoint 存檔時會改換行的寫法。"""
    return hashlib.sha256(re.sub(r"\s", "", text).encode()).hexdigest()[:10]


def _relationships(element: etree._Element) -> set[str]:
    start = f"{{{element.nsmap['r']}}}" if "r" in element.nsmap else None
    return {
        value
        for node in element.iter()
        for name, value in node.attrib.items()
        if start and name.startswith(start)
    }


def _walk(
    shapes: object,
    scale: tuple[float, float] = (1, 1),
    start: tuple[float, float] = (0, 0),
) -> Iterator[tuple[BaseShape, Rect]]:
    """每一個圖形和它在頁面上的位置，也包含群組裡面的。學生可以取消群組。"""
    for shape in shapes:
        if shape.left is None or shape.width is None:
            continue
        left = start[0] + shape.left * scale[0]
        top = start[1] + shape.top * scale[1]
        width, height = shape.width * scale[0], shape.height * scale[1]
        yield shape, Rect(*(value / Cm(1) for value in (left, top, width, height)))
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            inside = shape._element.grpSpPr.xfrm
            if inside is None or not (inside.chExt.cx and inside.chExt.cy):
                continue
            inner = (width / inside.chExt.cx, height / inside.chExt.cy)
            corner = (
                left - inside.chOff.x * inner[0],
                top - inside.chOff.y * inner[1],
            )
            yield from _walk(shape.shapes, inner, corner)


def _version_problem(presentation: object) -> str:
    """只看主辦的版面，所以學生填過、PowerPoint 存過的檔案也認得。"""
    size = (presentation.slide_width / Cm(1), presentation.slide_height / Cm(1))
    if any(abs(a - b) > PAGE_TOLERANCE for a, b in zip(size, PAGE)):
        return (
            f"頁面是 {size[0]:.1f} × {size[1]:.1f} 公分，"
            f"要是 {PAGE[0]:.1f} × {PAGE[1]:.1f} 公分。"
        )
    if len(presentation.slides) != 1:
        return f"有 {len(presentation.slides)} 頁，要剛好 1 頁。"
    texts: list[tuple[str, Rect]] = []
    rects = []
    for shape, rect in _walk(presentation.slides[0].shapes):
        if _is_ours(shape):
            continue
        rects.append(rect)
        if shape.has_text_frame:
            texts.append((re.sub(r"\s", "", shape.text_frame.text), rect))

    def has_label(text: str, expected: Rect) -> bool:
        return any(
            found == text and _is_near(rect.center, expected.center)
            for found, rect in texts
        )

    missing = [
        f"標題「{name}」"
        for name, expected in STUDENT_LABELS.items()
        if not has_label(name, expected)
    ]
    for name, section in SECTIONS.items():
        if not has_label(name, section.heading):
            missing.append(f"標題「{name}」")
        if not has_label(section.number, section.circle):
            missing.append(f"編號「{section.number}」")
        box = section.box
        if not any(
            _is_near((rect.left, rect.top), (box.left, box.top))
            and _is_near((rect.width, rect.height), (box.width, box.height))
            for rect in rects
        ):
            missing.append(f"「{name}」的格子")
    return f"原本的位置找不到{'、'.join(missing)}。" if missing else ""


def _is_near(point: tuple[float, float], expected: tuple[float, float]) -> bool:
    return all(abs(a - b) <= TOLERANCE for a, b in zip(point, expected))


def _emu(rect: Rect) -> tuple[Cm, Cm, Cm, Cm]:
    return Cm(rect.left), Cm(rect.top), Cm(rect.width), Cm(rect.height)


def _write_block(
    paragraph: _Paragraph, block: Block, item: TextItem, is_last: bool
) -> None:
    # 每一行的高度固定，才和 rotary_layout 算的一樣。
    paragraph.line_spacing = Pt(item.line_height)
    paragraph.space_before = Pt(0)
    paragraph.space_after = Pt(0 if is_last else round(item.gap / CM_PER_PT, 1))
    paragraph.alignment = PP_ALIGN.CENTER if item.is_centered else PP_ALIGN.LEFT
    properties = paragraph._p.get_or_add_pPr()
    if block.kind in ("bullet", "number"):
        indent = Pt(LIST_INDENT * item.size)
        properties.set("marL", str(indent))
        properties.set("indent", str(-indent))
        if block.kind == "number":
            bullet = etree.SubElement(properties, qn("a:buAutoNum"))
            bullet.set("type", "arabicPeriod")
            bullet.set("startAt", str(max(1, block.number)))
        else:
            etree.SubElement(properties, qn("a:buChar")).set("char", "•")
    else:
        properties.set("marL", "0")
        properties.set("indent", "0")
        etree.SubElement(properties, qn("a:buNone"))
    is_bold = item.is_bold or block.kind == "heading"
    for number, line in enumerate(block.text.splitlines()):
        if number:
            paragraph.add_line_break()
        # split 的奇數項是「**」裡面的字。
        for part, text in enumerate(BOLD.split(line)):
            if text:
                _write_run(paragraph, text, item.size, is_bold or part % 2 == 1)


def _write_run(paragraph: _Paragraph, text: str, size: int, is_bold: bool) -> None:
    run = paragraph.add_run()
    run.text = text
    font = run.font
    font.size, font.bold, font.name = Pt(size), is_bold, FONT
    font.color.rgb = COLOR
    properties = run._r.get_or_add_rPr()
    properties.set("lang", "zh-TW")
    etree.SubElement(properties, qn("a:ea")).set("typeface", FONT)


def _picture_content(picture: Picture, rect: Rect) -> bytes:
    """照海報上的大小做一張 JPEG：不裁切，太細長的補白邊，示意圖加上標記。"""
    image = open_flat(picture.path)
    low, high = PIXELS_PER_CM
    pixels = min(max(image.width / rect.width, low), high)
    size = (round(rect.width * pixels), round(rect.height * pixels))
    page = ImageOps.pad(image, size, Image.Resampling.LANCZOS, color="white")
    if picture.is_mock:
        with Image.open(MOCK_MARK) as opened:
            mark = opened.convert("RGB")
        scale = min(
            MARK_WIDTH * pixels / mark.width,
            MARK_SHARE * page.width / mark.width,
            MARK_SHARE * page.height / mark.height,
        )
        mark = ImageOps.scale(mark, scale, Image.Resampling.LANCZOS)
        page.paste(mark, (page.width - mark.width, 0))
    return to_jpeg(page, PICTURE_BYTES)
