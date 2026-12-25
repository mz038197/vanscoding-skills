"""育秀盃企劃書的版面。所有學生的企劃書都用同一個版面。"""

import shutil
import tempfile
from collections.abc import Mapping
from html import escape
from pathlib import Path

import chrome
import markup
from PIL import Image, ImageOps
from pypdf import PdfReader
from yuxiu_entry import DECLARATIONS, EMPTY, MAX_BYTES, PICTURE_FIELDS, Entry, Picture

STYLE = Path(__file__).parent.parent / "assets/proposal.css"
EMPTY_PARAGRAPH = f'<p class="empty">{EMPTY}</p>'
# 圖片放進 PDF 前先縮小：長邊像素、JPEG 品質。檔案太大時改用下一組。
PICTURE_SIZES = [(1800, 88), (1400, 75)]


def make_pdf(entry: Entry, target: Path) -> int:
    """產生企劃書，回傳頁數。"""
    browser = chrome.find_chrome()
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        page = folder / "proposal.html"
        page.write_text(_html(entry), "utf-8")
        printed = folder / "proposal.pdf"
        for side, quality in PICTURE_SIZES:
            for title, picture in entry.pictures.items():
                _shrink(picture.path, folder / _file_name(title), side, quality)
            printed.unlink(missing_ok=True)
            chrome.print_pdf(browser, page, printed)
            if printed.stat().st_size < MAX_BYTES:
                break
        shutil.copyfile(printed, target)
    return len(PdfReader(target).pages)


def _shrink(source: Path, target: Path, side: int, quality: int) -> None:
    with Image.open(source) as opened:
        # 重新存成 JPEG，也去掉照片裡的作者和位置資訊。
        image = ImageOps.exif_transpose(opened).convert("RGBA")
    image.thumbnail((side, side))
    flat = Image.new("RGB", image.size, "white")
    flat.paste(image, mask=image.getchannel("A"))
    flat.save(target, "JPEG", quality=quality)


def _file_name(title: str) -> str:
    return f"picture-{list(PICTURE_FIELDS).index(title)}.jpg"


def _html(entry: Entry) -> str:
    text = entry.texts.get

    def chapter(title: str, *parts: str) -> str:
        return f"<section><h2>{title}</h2>{''.join(parts)}</section>"

    def body(name: str) -> str:
        return markup.to_html(text(name, "")) or EMPTY_PARAGRAPH

    def value(content: str | None) -> str:
        return escape(content) if content else EMPTY

    info = entry.info
    declaration = "".join(
        f"<p>{'■' if info.get('舊作聲明') == choice else '□'} {sentence}</p>"
        for choice, sentence in DECLARATIONS.items()
    )
    name = text("作品名稱_中文")
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<title>{escape(name or "作品")} 企劃書</title>
<style>{STYLE.read_text("utf-8")}</style>
</head>
<body>
<header>
<p class="competition">第 24 屆育秀盃創意獎｜數位應用類 高中職組</p>
<h1>初賽作品企劃書</h1>
<table>
<tr><th>參賽編號</th><td>{value(info.get("競賽編號"))}</td></tr>
<tr><th>隊伍名稱</th><td>{value(info.get("隊伍名稱"))}</td></tr>
<tr><th>作品名稱（中文）</th><td>{value(name)}</td></tr>
<tr><th>作品名稱（英文）</th><td lang="en">{value(text("作品名稱_英文"))}</td></tr>
</table>
</header>
{
        chapter(
            "作品說明介紹",
            body("作品說明_中文"),
            f'<div lang="en" class="english">{body("作品說明_英文")}</div>',
        )
    }
{chapter("作品動機", body("作品動機"))}
{chapter("執行計劃（使用 AI 工具、執行方法）", body("執行計劃"))}
{
        chapter(
            "功能介紹、系統架構、操作介面、規格說明",
            body("功能介紹"),
            _figures(entry.pictures, ["架構圖"], "wide"),
            _figures(entry.pictures, ["畫面1", "畫面2", "畫面3"], "screens"),
        )
    }
{chapter("預期結果、用途、影響、效益", body("預期結果"))}
{chapter("作品圖", _figures(entry.pictures, ["作品圖1", "作品圖2"], "wide"))}
{chapter("參與其它競賽、修改舊作說明", body("其它競賽"), declaration)}
</body>
</html>
"""


def _figures(pictures: Mapping[str, Picture], titles: list[str], style: str) -> str:
    figures = [
        f'<figure><div class="picture"><img src="{_file_name(title)}" alt="">'
        + ('<span class="mock">示意圖</span>' if picture.is_mock else "")
        + f"</div><figcaption>{escape(picture.caption)}</figcaption></figure>"
        for title in titles
        if (picture := pictures.get(title))
    ]
    if not figures:
        return '<p class="empty">（圖片尚未填寫或尚未確認）</p>'
    return f'<div class="figures {style}">{"".join(figures)}</div>'
