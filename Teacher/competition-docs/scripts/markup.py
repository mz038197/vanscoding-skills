"""學生文字的記號：段落、### 小標題、清單和 **粗體**。算字數和變成 HTML 都用同一份解析。"""

import re
import unicodedata
from dataclasses import dataclass
from html import escape

UNSUPPORTED = {
    r"^\s*\|": "表格",
    r"^\s*(```|~~~)": "程式碼區塊",
    r"`[^`\n]+`": "程式碼記號「`」",
    r"!?\[[^\]\n]*\]\(": "連結或圖片",
    r"^\s*>": "引用記號「>」",
    r"^\s*([-*_])(\s*\1){2,}\s*$": "分隔線",
    r"^\s*(#[^\s#]|#+\s*$)": "標題記號「#」，後面要有空格和標題",
    # 前後是空白或標點才算記號，「鏡頭*1、馬達*2」和「__init__.py」是一般的文字。
    r"\*{3}|(?<![\w*])\*(?![\s*])[^*\n]*(?<!\s)\*(?![\w*])": "斜體記號「*」",
    r"(?<!\w)_(?!\s)[^\n]*?(?<!\s)_(?!\.?\w)": "底線記號「_」",
    r"~~[^~\n]+~~": "刪除線記號「~~」",
}

# 中文一個字（包含注音）算 1，英文一個單字或一個數字算 1。標點不算。
WORD = re.compile(
    r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3105-\u312f\U00020000-\U0003ffff]"
    r"|[^\W_\u3040-\U0003ffff]+(?:['’.\-][^\W_\u3040-\U0003ffff]+)*"
)
# 「2**3」的兩邊都是數字，不是粗體。
BOLD = re.compile(r"(?:(?<!\d)\*\*|\*\*(?!\d))(.+?)\*\*")
CHINESE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]")


@dataclass(frozen=True)
class Block:
    kind: str  # paragraph、heading、bullet、number
    text: str
    number: int = 0


def parse(text: str) -> list[Block]:
    blocks: list[Block] = []
    paragraph: list[str] = []

    def end_paragraph() -> None:
        if paragraph:
            blocks.append(Block("paragraph", "\n".join(paragraph)))
            paragraph.clear()

    for line in text.splitlines():
        line = line.strip()
        if not line:
            end_paragraph()
        elif match := re.match(r"(?:#\s|##+)\s*(.+)$", line):
            end_paragraph()
            blocks.append(Block("heading", match[1]))
        elif match := re.match(r"[-*+•]\s+(.+)$", line):
            end_paragraph()
            blocks.append(Block("bullet", match[1]))
        elif match := re.match(r"(\d{1,3})[.)、]\s+(.+)$", line):
            end_paragraph()
            blocks.append(Block("number", match[2], int(match[1])))
        else:
            paragraph.append(line)
    end_paragraph()
    return blocks


def unsupported(text: str) -> list[str]:
    """這份解析不認得的記號。它們會照原樣印在文件上，所以請學生改掉。"""
    found = [
        name
        for pattern, name in UNSUPPORTED.items()
        if re.search(pattern, text, re.MULTILINE)
    ]
    if any("**" in strip_bold(block.text) for block in parse(text)):
        found.append("沒有成對的粗體記號「**」")
    return found


def count_words(text: str) -> int:
    # 全形的英文和數字先變成半形，才算得到。
    return sum(
        len(WORD.findall(unicodedata.normalize("NFKC", strip_bold(block.text))))
        for block in parse(text)
    )


def count_chinese(text: str) -> int:
    return len(CHINESE.findall(text))


def to_plain(text: str) -> str:
    """給官網貼上用的純文字。"""
    lines: list[str] = []
    previous = ""
    for block in parse(text):
        if lines and not (
            block.kind == previous and block.kind in ("bullet", "number")
        ):
            lines.append("")
        mark = {"bullet": "- ", "number": f"{block.number}. "}.get(block.kind, "")
        lines.append(mark + strip_bold(block.text))
        previous = block.kind
    return "\n".join(lines)


def to_html(text: str) -> str:
    html: list[str] = []
    open_list = ""
    for block in parse(text):
        wanted = {"bullet": "ul", "number": "ol"}.get(block.kind, "")
        if wanted != open_list:
            if open_list:
                html.append(f"</{open_list}>")
            if wanted:
                html.append(f"<{wanted}>")
            open_list = wanted
        body = BOLD.sub(r"<strong>\1</strong>", escape(block.text))
        body = body.replace("\n", "<br>")
        if block.kind == "heading":
            html.append(f"<h3>{body}</h3>")
        elif block.kind == "paragraph":
            html.append(f"<p>{body}</p>")
        elif block.kind == "number":
            html.append(f'<li value="{block.number}">{body}</li>')
        else:
            html.append(f"<li>{body}</li>")
    if open_list:
        html.append(f"</{open_list}>")
    return "\n".join(html)


def strip_bold(text: str) -> str:
    return BOLD.sub(r"\1", text)
