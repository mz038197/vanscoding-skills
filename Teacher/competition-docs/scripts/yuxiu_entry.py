"""育秀盃要填的內容：範本、每一項的規則，以及讀進來時的檢查。"""

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import markup
from names import NAMES_FILE, NAMES_TEMPLATE, Names
from palettes import PALETTES
from PIL import Image
from workspace import (
    FOLDER_NAME,
    PICTURES,
    Problem,
    Unreadable,
    Workspace,
    parse_fields,
    read_text,
)

NAME = "育秀盃"
MAX_BYTES = 5_000_000
MAX_PAGES = 10
EMPTY = "（尚未填寫或尚未確認）"
MAX_DESCRIPTION_WORDS = 500


@dataclass(frozen=True)
class TextRule:
    """「文字」資料夾裡的一段文字。"""

    label: str
    minimum: int = 0
    maximum: int = 0
    unit: str = "字"
    one_line: bool = False
    english: bool = False
    # 可以只寫「無」或「沒有」。
    may_be_none: bool = False


TEXTS = {
    "作品名稱_中文": TextRule("作品名稱（中文）", one_line=True),
    "作品名稱_英文": TextRule("作品名稱（英文）", one_line=True, english=True),
    "作品說明_中文": TextRule("作品說明介紹（中文）", 250, 300),
    "作品說明_英文": TextRule(
        "作品說明介紹（英文）", 120, 150, unit="個單字", english=True
    ),
    "作品動機": TextRule("作品動機", 200, 300),
    "執行計劃": TextRule("執行計劃（使用 AI 工具、執行方法）", 200, 300),
    "功能介紹": TextRule("功能介紹、系統架構、操作介面、規格說明", 400, 600),
    "預期結果": TextRule("預期結果、用途、影響、效益（含商業或服務模式）", 200, 300),
    "其它競賽": TextRule(
        "參與其它競賽、修改舊作說明（沒有就寫「無」）", may_be_none=True
    ),
}
NONE = ("無", "沒有")
# 整段只有這些字時，是暫時的文字，不是內容。「尚未成功隊」不算。
PLACEHOLDER = re.compile(
    r"(還沒|還未|尚未|未)(有|取名|命名|決定|確定|想好|想到|填寫?|寫好?)?"
    r"|未定|暫定|待(定|補|填|寫|決定|確認|確定|命名|取名|補充)"
    r"|不知道|不確定|無|沒有|暫無|tbd|tba|todo|n/?a|none|untitled",
    re.IGNORECASE,
)

POSTER_FILE = "海報.md"
# 海報的每一段有中文和英文。長度是照海報的版面訂的，評審站著也看得完。
POSTER_TEXTS = {
    "一句話介紹": (10, 24, 4, 16),
    "問題": (25, 50, 12, 30),
    "步驟1": (4, 16, 2, 10),
    "步驟2": (4, 16, 2, 10),
    "步驟3": (4, 16, 2, 10),
    "亮點1": (6, 24, 3, 12),
    "亮點2": (6, 24, 3, 12),
    "亮點3": (6, 24, 3, 12),
}
POSTER_RULES = {
    part: {
        "中文": TextRule(f"{part}（中文）", low, high, one_line=True),
        "英文": TextRule(
            f"{part}（英文）", few, many, "個單字", one_line=True, english=True
        ),
    }
    for part, (low, high, few, many) in POSTER_TEXTS.items()
}

INFO_FILE = "基本資料.md"
INFO_TEMPLATE = """\
# 育秀盃基本資料

<!--
這幾項由學生自己決定。
競賽編號：到育秀盃官網註冊後，主辦會寄到信箱。
舊作聲明：填「未使用」或「採用」。
  未使用：作品沒有使用團隊得過獎的作品。
  採用：作品採用團隊得過獎的作品，和舊作至少有 50% 不同。差異寫在「文字/其它競賽.md」。
配色：海報的顏色，填「晴空」（藍和黃）、「森林」（綠和珊瑚橘）或「暖陽」（金黃和深紫）。
-->

競賽編號：
隊伍名稱：
舊作聲明：
配色：
"""

INFO_FIXES = {
    "競賽編號": "學生到育秀盃官網註冊，再把信箱收到的編號填進來。編號只有英文字母、數字、「-」和「_」。",
    "隊伍名稱": "學生填自己的隊伍名稱。",
    "舊作聲明": "學生自己選，填「未使用」或「採用」。",
    "配色": f"學生選海報的顏色，填{'、'.join(f'「{name}」' for name in PALETTES)}其中一個。",
}
DECLARATIONS = {
    "未使用": "本專案開發之作品未使用團隊曾獲競賽獎勵之作品。",
    "採用": "本專案開發之作品採用團隊曾獲競賽獎勵之作品，至少應有 50% 差異，說明如上。",
}

# Coding Agent 寫的作品狀況。只用在最後的清單，不會讓檔案變成草稿。
STATUS_FILE = "作品狀況.md"
THEME_TITLE = "主題"
THEME_FITS = "符合"
THEME_MAY_NOT_FIT = "可能不符"
PLANNED_TITLE = "預計的功能"
STATUS_TEMPLATE = f"""\
# 作品狀況

<!-- 這個檔只用在最後的清單，不會放進文件，也不用確認。 -->

## {THEME_TITLE}
<!-- 作品和校園的「教、學、管」有沒有關係，寫「{THEME_FITS}」或「{THEME_MAY_NOT_FIT}」 -->

## {PLANNED_TITLE}
<!-- 還沒做好的功能，一行一個，用「- 」開頭。都做好了就寫「無」 -->
"""

PICTURES_FILE = "圖片說明.md"
# 每張圖片的欄位。架構圖不是作品畫面，所以沒有「示意圖」這一欄。
PICTURE_FIELDS = {
    "架構圖": ("檔案", "說明"),
    "畫面1": ("檔案", "說明", "示意圖"),
    "畫面2": ("檔案", "說明", "示意圖"),
    "畫面3": ("檔案", "說明", "示意圖"),
    "作品圖1": ("檔案", "說明", "示意圖"),
    "作品圖2": ("檔案", "說明", "示意圖"),
}
# 要另外上傳的作品圖片，和它的檔名。
WORKS = {"作品圖1": "圖片1", "作品圖2": "圖片2"}
OPTIONAL_PICTURES = {"畫面2", "畫面3"}
# 學生看過圖片以後，用「看過」加標題確認，例如「看過畫面1」。
SEEN = "看過"


def templates() -> dict[str, str]:
    """init 要建立的檔案，檔名從「比賽文件」開始算。"""
    files = {
        INFO_FILE: INFO_TEMPLATE,
        PICTURES_FILE: _pictures_template(),
        POSTER_FILE: _poster_template(),
        STATUS_FILE: STATUS_TEMPLATE,
    }
    for name, rule in TEXTS.items():
        limit = (
            f"，{rule.minimum}～{rule.maximum} {rule.unit}"
            if rule.maximum
            else "，只寫一行"
            if rule.one_line
            else ""
        )
        files[f"文字/{name}.md"] = f"<!-- {rule.label}{limit} -->\n"
    return {NAMES_FILE: NAMES_TEMPLATE} | {
        f"{NAME}/{file}": content for file, content in files.items()
    }


def _poster_template() -> str:
    lines = [
        "# 育秀盃海報的文字",
        "",
        "<!--",
        "每一段寫一行中文和一行英文。評審是站著看海報，所以要短。",
        "作品名稱和主畫面不用寫，小程式會用「文字/作品名稱」和「圖片說明」的畫面1。",
        "-->",
    ]
    for part, rules in POSTER_RULES.items():
        limits = "，".join(
            f"{language} {rule.minimum}～{rule.maximum} {rule.unit}"
            for language, rule in rules.items()
        )
        lines += ["", f"## {part}", f"<!-- {limits} -->"]
        lines += [f"{language}：" for language in rules]
    return "\n".join(lines) + "\n"


def _pictures_template() -> str:
    lines = [
        "# 育秀盃的圖片",
        "",
        "<!--",
        "先把圖片放進「比賽文件/圖片」，再把檔名寫在「檔案：」後面。",
        "示意圖：不是作品真的畫面就填「是」，真的截圖填「否」。",
        "畫面2 和畫面3 可以不填。",
        "-->",
    ]
    for title, fields in PICTURE_FIELDS.items():
        lines += ["", f"## {title}", *(f"{name}：" for name in fields)]
    return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class Picture:
    path: Path
    caption: str
    is_mock: bool


@dataclass(frozen=True)
class PosterText:
    chinese: str
    english: str


@dataclass
class Entry:
    """可以放進文件的內容。沒填、填錯或還沒確認的內容不在裡面，名字換成「（名字）」。"""

    info: dict[str, str] = field(default_factory=dict)
    texts: dict[str, str] = field(default_factory=dict)
    pictures: dict[str, Picture] = field(default_factory=dict)
    # 海報的每一段，名稱和 POSTER_RULES 一樣。
    poster: dict[str, PosterText] = field(default_factory=dict)


def load(workspace: Workspace, names: Names) -> tuple[Entry, list[Problem]]:
    """讀全部的內容，並列出內容的所有問題。"""
    folder = workspace.root / NAME
    entry = Entry()
    problems = [*names.problems]
    problems += _load_info(folder, entry, names)
    problems += _load_texts(workspace, entry, names)
    problems += _load_pictures(workspace, entry, names)
    problems += _load_poster(workspace, entry, names)
    if (
        entry.info.get("舊作聲明") == "採用"
        and _bare(entry.texts.get("其它競賽", "")) in NONE
    ):
        problems.append(
            Problem(
                "文字/其它競賽.md",
                "舊作聲明是「採用」，但這裡寫「無」",
                "寫出舊作的名稱、得過的獎，以及這次改了哪些地方。",
            )
        )
    return entry, problems


def _bare(text: str) -> str:
    """拿掉前後的標點、記號和空白。只有標點時是空的。"""
    return re.sub(r"^[\W_]+|[\W_]+$", "", unicodedata.normalize("NFKC", text))


def _is_placeholder(text: str) -> bool:
    """「還沒取名」或「???」這種暫時的文字。"""
    bare = _bare(text)
    return not bare or PLACEHOLDER.fullmatch(bare) is not None


def _name_problems(
    names: Names, where: str, text: str, part: str = ""
) -> list[Problem]:
    """文字裡有沒有名字檔的名字。沒有 part 時，說是第幾段，空一行算下一段。"""
    found = names.find(text)
    if part:
        places = [part] if found else []
    else:
        starts = [m.start() for m in re.finditer(r"\S(?:.|\n(?!\n))*", text)]
        numbers = [sum(first <= start for first in starts) for start, _ in found]
        places = [f"第 {number} 段" for number in dict.fromkeys(numbers)]
    return [
        Problem(
            where,
            f"{place}有名字檔裡的名字",
            "學生自己改這一段，換成不寫名字的說法，例如「我們學校」。",
        )
        for place in places
    ]


def _load_info(folder: Path, entry: Entry, names: Names) -> list[Problem]:
    try:
        text = read_text(folder / INFO_FILE)
    except Unreadable as error:
        return [error.at(INFO_FILE)]
    sections, problems = parse_fields(
        text, INFO_FILE, {"": tuple(INFO_FIXES)}, names.quote
    )
    fields = sections[""].fields if "" in sections else {}
    for name, fix in INFO_FIXES.items():
        value = unicodedata.normalize("NFKC", fields.get(name, ""))
        valid = {
            # 競賽編號會變成檔名，所以也擋掉「還沒拿到」這種暫時的文字。
            "競賽編號": re.fullmatch(r"(?=.*[0-9])[A-Za-z0-9_-]+", value),
            "隊伍名稱": value and not _is_placeholder(value),
            "舊作聲明": value in DECLARATIONS,
            "配色": value in PALETTES,
        }[name]
        if not value:
            problems.append(Problem(INFO_FILE, f"還沒填「{name}」", fix))
        elif not valid:
            problems.append(
                Problem(INFO_FILE, f"{name}不能是「{names.quote(value)}」", fix)
            )
        elif found := _name_problems(names, INFO_FILE, value, f"{name}："):
            problems += found
            # 競賽編號會變成檔名，所以有名字時不用它。
            if name == "隊伍名稱":
                entry.info[name] = names.mask(fields[name])
        else:
            entry.info[name] = fields[name] if name == "隊伍名稱" else value
    return problems


def content_problems(name: str, text: str, names: Names) -> list[Problem]:
    """一個可以確認的檔案，內容自己的規則。"""
    if name == "海報":
        return _parse_poster(text, names)[1]
    if name == "圖片說明":
        return _parse_pictures(text, names)[1]
    file = f"文字/{name}.md"
    return _rule_problems(TEXTS[name], file, text) + _name_problems(names, file, text)


def is_empty(name: str, text: str) -> bool:
    """一個可以確認的檔案，學生還沒有寫任何內容。"""
    if name in ("海報", "圖片說明"):
        # 標題和後面空白的「欄位：」是範本的，不是內容。
        text = re.sub(r"^\s*(#.*|[^：:\n]*[：:]\s*)$", "", text, flags=re.MULTILINE)
    return not text.strip()


def _parse_poster(
    text: str, names: Names
) -> tuple[dict[str, PosterText], list[Problem]]:
    allowed = {part: tuple(rules) for part, rules in POSTER_RULES.items()}
    sections, problems = parse_fields(text, POSTER_FILE, allowed, names.quote)
    poster = {}
    for part, rules in POSTER_RULES.items():
        fields = sections[part].fields if part in sections else {}
        for language, rule in rules.items():
            problems += _rule_problems(
                rule, POSTER_FILE, fields.get(language, ""), f"{rule.label}："
            )
            problems += _name_problems(
                names, POSTER_FILE, fields.get(language, ""), f"{rule.label}："
            )
        if any(fields.values()):
            poster[part] = PosterText(
                names.mask(fields.get("中文", "")), names.mask(fields.get("英文", ""))
            )
    return poster, problems


def _load_poster(workspace: Workspace, entry: Entry, names: Names) -> list[Problem]:
    try:
        text = read_text(workspace.root / NAME / POSTER_FILE)
    except Unreadable as error:
        return [error.at(POSTER_FILE)]
    poster, problems = _parse_poster(text, names)
    if unconfirmed := _confirmation_problem(workspace, "海報", text):
        problems += unconfirmed
    else:
        entry.poster = poster
    return problems


def _rule_problems(
    rule: TextRule, where: str, text: str, part: str = ""
) -> list[Problem]:
    """一段文字的規則。一個檔案有好幾段時，part 說明是哪一段。"""
    if not text:
        return [
            Problem(where, f"{part}還沒有內容", f"寫好「{rule.label}」，再請學生確認。")
        ]
    if _is_placeholder(text) and not (rule.may_be_none and _bare(text) in NONE):
        return [
            Problem(
                where,
                f"{part or '這'}是暫時的文字「{text}」",
                f"寫好「{rule.label}」，再請學生確認。還沒決定就留空白。",
            )
        ]
    problems = [
        Problem(
            where,
            f"{part}不能用{mark}",
            "拿掉記號，只留下文字。"
            if rule.one_line
            else "改成一般的段落、「### 小標題」、清單或「**粗體**」。",
        )
        for mark in markup.unsupported(text)
    ]
    if rule.one_line:
        blocks = markup.parse(text)
        if len(text.splitlines()) > 1 or blocks[0].kind != "paragraph" or "**" in text:
            problems.append(
                Problem(
                    where,
                    f"{rule.label}只能寫一行，也不能加編號或記號",
                    "只留下一行文字。",
                )
            )
    count = markup.count_words(text)
    chinese = markup.count_chinese(text)
    if rule.english and chinese:
        problems.append(Problem(where, f"{part}英文裡有中文", "把中文的部分翻成英文。"))
    # 中文的段落裡可以有工具的英文名稱，但是中文至少要有一半。只有一行的不算比例。
    mostly_english = not rule.one_line and chinese * 2 < count
    if not rule.english and (not chinese or (rule.maximum and mostly_english)):
        problems.append(
            Problem(
                where, f"{part}這一段要用中文寫", "把英文的部分改成中文，再請學生確認。"
            )
        )
    if rule.maximum and not rule.minimum <= count <= rule.maximum:
        change = (
            f"再加 {rule.minimum - count} {rule.unit}以上"
            if count < rule.minimum
            else f"刪掉 {count - rule.maximum} {rule.unit}以上"
        )
        problems.append(
            Problem(
                where,
                f"{part}現在 {count} {rule.unit}，要 {rule.minimum}～{rule.maximum} {rule.unit}",
                f"{change}，再請學生確認。",
            )
        )
    return problems


def _confirmation_problem(workspace: Workspace, name: str, text: str) -> list[Problem]:
    file = confirmable_files()[name]
    confirmed = workspace.is_confirmed(f"{NAME}/{file}", text.encode())
    if confirmed:
        return []
    what = "學生還沒確認" if confirmed is None else "確認以後又改過"
    fix = f"請學生看過，同意後執行 check {NAME} --confirm {name}。"
    return [Problem(file, what, fix)]


def _load_texts(workspace: Workspace, entry: Entry, names: Names) -> list[Problem]:
    folder = workspace.root / NAME / "文字"
    problems = []
    contents = {}
    for name in TEXTS:
        try:
            text = read_text(folder / f"{name}.md")
        except Unreadable as error:
            problems.append(error.at(f"文字/{name}.md"))
            continue
        problems += content_problems(name, text, names)
        if not text:
            continue
        contents[name] = text
        if unconfirmed := _confirmation_problem(workspace, name, text):
            problems += unconfirmed
        else:
            entry.texts[name] = names.mask(text)
    total = sum(
        markup.count_words(text)
        for name, text in contents.items()
        if name.startswith(("作品名稱", "作品說明"))
    )
    if total > MAX_DESCRIPTION_WORDS:
        problems.append(
            Problem(
                "文字",
                f"作品名稱和作品說明的中英文合計 {total}，不能超過 {MAX_DESCRIPTION_WORDS}",
                "縮短作品名稱或作品說明，再請學生確認。",
            )
        )
    return problems


def _parse_pictures(
    text: str, names: Names
) -> tuple[dict[str, dict[str, str]], list[Problem]]:
    """每張圖片的欄位，沒有填的可以不放的圖片不在裡面。"""
    sections, problems = parse_fields(text, PICTURES_FILE, PICTURE_FIELDS, names.quote)
    pictures = {}
    for title, required in PICTURE_FIELDS.items():
        fields = sections[title].fields if title in sections else {}
        if title in OPTIONAL_PICTURES and not any(fields.values()):
            continue
        pictures[title] = fields
        problems += [
            Problem(PICTURES_FILE, f"{title}：還沒填「{name}」", PICTURE_FIXES[name])
            for name in required
            if not fields.get(name)
        ]
        mock = fields.get("示意圖", "")
        if mock and mock not in MOCK_VALUES:
            problems.append(
                Problem(
                    PICTURES_FILE,
                    f"{title}：示意圖不能是「{names.quote(mock)}」",
                    PICTURE_FIXES["示意圖"],
                )
            )
        if caption := fields.get("說明", ""):
            part = f"{title}：說明"
            rule = TextRule(part, one_line=True)
            problems += _rule_problems(rule, PICTURES_FILE, caption, part)
            problems += _name_problems(names, PICTURES_FILE, caption, part)
    return pictures, problems


def _load_pictures(workspace: Workspace, entry: Entry, names: Names) -> list[Problem]:
    try:
        text = read_text(workspace.root / NAME / PICTURES_FILE)
    except Unreadable as error:
        return [error.at(PICTURES_FILE)]
    parsed, problems = _parse_pictures(text, names)
    pictures = {}
    for title, fields in parsed.items():
        found, picture = _load_picture(workspace, title, fields, names)
        problems += found
        if picture:
            pictures[title] = picture
    works = [pictures[t].path for t in WORKS if t in pictures]
    if len(works) == 2 and works[0] == works[1]:
        problems.append(
            Problem(PICTURES_FILE, "兩張作品圖是同一張", "選兩張不一樣的圖片。")
        )
    if unconfirmed := _confirmation_problem(workspace, "圖片說明", text):
        problems += unconfirmed
    else:
        entry.pictures = pictures
    return problems


PICTURE_FIXES = {
    "檔案": f"把圖片放進「{FOLDER_NAME}/{PICTURES}」，再填檔名，例如：首頁.png。",
    "說明": "用一句話說明圖片裡有什麼。",
    "示意圖": "不是作品真的畫面就填「是」，真的截圖填「否」。",
}
MOCK_VALUES = ("是", "否")


def _load_picture(
    workspace: Workspace, title: str, fields: dict[str, str], names: Names
) -> tuple[list[Problem], Picture | None]:
    """圖片檔案的問題，和可以放進文件的圖片。欄位的問題在 _parse_pictures。"""
    if not fields.get("檔案"):
        return [], None
    path = _find_picture(workspace, title, fields, names)
    if isinstance(path, Problem):
        return [path], None
    # 圖片換過以後，內容的指紋不同，要重新確認。
    seen = workspace.is_confirmed(_seen_key(title), path.read_bytes())
    unseen = Problem(
        PICTURES_FILE,
        f"{title}：學生還沒確認看過這張圖片"
        if seen is None
        else f"{title}：確認以後又換過圖片",
        f"請學生打開「{FOLDER_NAME}/{PICTURES}」裡的這張圖片，看圖片裡有沒有學校、系所、"
        f"老師或組員的名字。沒有的話，執行 check {NAME} --confirm {SEEN}{title}。",
    )
    problems = [] if seen else [unseen]
    mock = fields.get("示意圖")
    needs_mock = "示意圖" in PICTURE_FIELDS[title]
    if not fields.get("說明") or (needs_mock and mock not in MOCK_VALUES):
        return problems, None
    # 還沒看過的圖片也放進草稿，學生才看得到版面。
    return problems, Picture(path, names.mask(fields["說明"]), mock == "是")


def _find_picture(
    workspace: Workspace, title: str, fields: dict[str, str], names: Names
) -> Path | Problem:
    """圖片的位置，而且確定打得開。"""
    file = fields.get("檔案", "")
    folder = (workspace.root / PICTURES).resolve()
    path = (folder / file).resolve()
    fix = PICTURE_FIXES["檔案"]
    if not file:
        what = "還沒填「檔案」"
    elif not path.is_relative_to(folder):
        what = "圖片不在規定的資料夾"
    elif not path.is_file():
        what = f"找不到圖片「{names.quote(file)}」"
    else:
        try:
            with Image.open(path) as image:
                image.load()
            return path
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            what = f"打不開圖片「{names.quote(file)}」"
            fix = "換成 PNG 或 JPEG 圖片，或換一張比較小的圖片。"
    return Problem(PICTURES_FILE, f"{title}：{what}", fix)


def _seen_key(title: str) -> str:
    return f"{NAME}/{SEEN}{title}"


def seen_picture(
    workspace: Workspace, title: str, names: Names
) -> tuple[str, bytes, str] | Problem:
    """學生看過的圖片：確認紀錄的名稱、圖片的內容和檔名。"""
    try:
        text = read_text(workspace.root / NAME / PICTURES_FILE)
    except Unreadable as error:
        return error.at(PICTURES_FILE)
    fields = _parse_pictures(text, names)[0].get(title, {})
    path = _find_picture(workspace, title, fields, names)
    if isinstance(path, Problem):
        return path
    return _seen_key(title), path.read_bytes(), fields["檔案"]


def confirmable_files() -> dict[str, str]:
    """可以確認的名稱和它的檔案。"""
    return {name: f"文字/{name}.md" for name in TEXTS} | {
        "圖片說明": PICTURES_FILE,
        "海報": POSTER_FILE,
    }
