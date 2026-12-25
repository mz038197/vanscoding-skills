"""育秀盃海報的版面。所有學生的海報都用同一個版面，只換文字、圖片和配色。"""

import re
import tempfile
from html import escape
from pathlib import Path

import chrome
import pictures
from palettes import DEFAULT_PALETTE, PALETTES
from PIL import Image
from workspace import Stop
from yuxiu_entry import EMPTY, Entry

ASSETS = Path(__file__).parent.parent / "assets"
MAIN_PICTURE = "畫面1"
# 比這個比例寬的主畫面放在中間一整排，其他的放在右邊。
WIDE_RATIO = 1.15
MAX_SIDE = 3000


def make_poster(entry: Entry) -> tuple[Image.Image, bool]:
    """產生海報，回傳圖片和「文字是不是都放得下」。"""
    browser = chrome.find_chrome()
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        ratio = 16 / 9
        if main := entry.pictures.get(MAIN_PICTURE):
            image = pictures.open_flat(main.path)
            ratio = image.width / image.height
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            image.save(folder / "main.png")
        page = folder / "poster.html"
        page.write_text(_html(entry, ratio), "utf-8")
        shot = folder / "poster.png"
        dom = chrome.take_screenshot(browser, page, shot, pictures.A3_PORTRAIT)
        with Image.open(shot) as image:
            poster = image.convert("RGB")
    fits = re.search(r'<html[^>]*\bdata-fits="(yes|no)"', dom)
    if not fits:
        raise Stop("Chrome 沒有排好海報。請更新 Google Chrome，再執行一次。")
    return poster, fits[1] == "yes"


def _html(entry: Entry, ratio: float) -> str:
    colors = PALETTES[entry.info.get("配色", DEFAULT_PALETTE)]
    variables = "".join(
        f"--{name.replace('_', '-')}:{color};" for name, color in colors.items()
    )

    def part(name: str) -> str:
        text = entry.poster.get(name)
        chinese, english = (text.chinese, text.english) if text else (EMPTY, "")
        return _both(chinese, english, "p")

    def items(name: str) -> str:
        return "".join(f"<li>{part(f'{name}{number}')}</li>" for number in (1, 2, 3))

    main = entry.pictures.get(MAIN_PICTURE)
    picture = '<img src="main.png" alt="">' if main else f"<p>{EMPTY}</p>"
    mark = '<span class="mock">示意圖</span>' if main and main.is_mock else ""
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<title>海報</title>
<style>:root{{{variables}}}
{(ASSETS / "poster.css").read_text("utf-8")}</style>
</head>
<body>
<main class="{"wide" if ratio > WIDE_RATIO else "tall"}" data-ratio="{ratio:.4f}">
<div class="field"></div>
<div class="circle"></div>
<header>
<h1><span>{escape(entry.texts.get("作品名稱_中文", EMPTY))}</span></h1>
<p class="name" lang="en">{escape(entry.texts.get("作品名稱_英文", ""))}</p>
</header>
<section class="intro">{part("一句話介紹")}</section>
<div class="stage"><div class="shot">{picture}{mark}</div></div>
<section class="problem">{_both("遇到的問題", "The problem", "h2")}<div>{
        part("問題")
    }</div></section>
<section class="steps">{_both("怎麼使用", "How it works", "h2")}<ol>{
        items("步驟")
    }</ol></section>
<section class="highlights">{_both("三個亮點", "Highlights", "h2")}<ul>{
        items("亮點")
    }</ul></section>
</main>
<script>{(ASSETS / "poster.js").read_text("utf-8")}</script>
</body>
</html>
"""


def _both(chinese: str, english: str, tag: str) -> str:
    return (
        f'<{tag}><span class="zh">{escape(chinese)}</span>'
        f'<span class="en" lang="en">{escape(english)}</span></{tag}>'
    )
