"""育秀盃的三個功能裡和比賽有關的部分：確認文字、檢查和產生檔案。"""

import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import markup
import pictures
import poster
import proposal
from palettes import DEFAULT_PALETTE, PALETTES
from workspace import Problem, Stop, Unreadable, Workspace, read_text
from yuxiu_entry import (
    EMPTY,
    MAX_BYTES,
    MAX_PAGES,
    NAME,
    POSTER_FILE,
    TEXTS,
    WORKS,
    Entry,
    confirmable_files,
    load,
    poster_problems,
    text_problems,
)

FILE_ORDER = [
    "企劃書.pdf",
    "作品名稱和說明.txt",
    "海報.jpg",
    *(f"{file}.jpg" for file in WORKS.values()),
]


def confirm(workspace: Workspace, names: list[str]) -> int:
    """記錄學生確認過的內容，並印出記錄的是哪一份內容。"""
    files = confirmable_files()
    names = [name.removesuffix(".md") for name in names]
    if unknown := [name for name in names if name not in files]:
        raise Stop(
            f"不認得「{'、'.join(unknown)}」。可以確認的名稱是：{'、'.join(files)}。"
        )
    contents = {}
    problems = []
    for name in names:
        try:
            text = read_text(workspace.root / NAME / files[name])
        except Unreadable as error:
            problems.append(error.at(files[name]))
            continue
        if not text:
            problems += [
                Problem(files[name], "還沒有內容", "先寫好內容，再請學生確認。")
            ]
        contents[name] = text
    if problems:
        print("沒有記錄任何確認：")
        print_problems(problems)
        return 1
    workspace.confirm({f"{NAME}/{files[n]}": t.encode() for n, t in contents.items()})
    for name, text in contents.items():
        print(f"已記錄學生確認的「{name}」：\n{text}\n")
    reminders = [
        problem
        for name, text in contents.items()
        for problem in _content_problems(name, text)
    ]
    if reminders:
        print("內容已經記錄，但是還有規則沒通過。改完要再確認一次：")
        print_problems(reminders)
    return 0


def _content_problems(name: str, text: str) -> list[Problem]:
    if name == "海報":
        return poster_problems(text)
    return text_problems(name, text) if name in TEXTS else []


def print_problems(problems: list[Problem]) -> None:
    for number, problem in enumerate(problems, 1):
        print(f"{number}. {problem}")


def build(workspace: Workspace, write: bool) -> int:
    """檢查全部的規則。write 是 True 時也產生檔案。"""
    entry, problems = load(workspace)
    try:
        files, found = _make_files(entry)
    except Stop:
        if problems:
            print(f"目前有 {len(problems)} 件事要改：")
            print_problems(problems)
        raise
    problems += found
    if problems:
        print(f"檢查沒有通過，有 {len(problems)} 件事要改：")
        print_problems(problems)
    else:
        print("檢查全部通過。")
    if write:
        _write_files(workspace, entry, files, is_draft=bool(problems))
    return 1 if problems else 0


def _make_files(entry: Entry) -> tuple[dict[str, bytes], list[Problem]]:
    """產生全部的檔案，回傳內容和檔案本身的問題。檔名還沒有競賽編號。"""
    files = {}
    problems = []
    paper = PALETTES[entry.info.get("配色", DEFAULT_PALETTE)]["paper"]
    # 海報和企劃書各開一個 Chrome，同時做比較快。
    with tempfile.TemporaryDirectory() as name, ThreadPoolExecutor(1) as pool:
        making_poster = pool.submit(poster.make_poster, entry)
        folder = Path(name)
        works = {}
        for title, file in WORKS.items():
            if picture := entry.pictures.get(title):
                page = pictures.make_a3(picture.path, picture.is_mock, paper)
                files[f"{file}.jpg"] = pictures.to_jpeg(page, MAX_BYTES)
                works[title] = folder / f"{file}.jpg"
                works[title].write_bytes(files[f"{file}.jpg"])
        pdf = folder / "企劃書.pdf"
        pages = proposal.make_pdf(entry, works, pdf)
        files["企劃書.pdf"] = pdf.read_bytes()
        image, fits = making_poster.result()
    files["海報.jpg"] = pictures.to_jpeg(image, MAX_BYTES)
    files["作品名稱和說明.txt"] = _website_text(entry).encode()

    if pages > MAX_PAGES:
        problems.append(
            Problem(
                "企劃書",
                f"現在 {pages} 頁，不能超過 {MAX_PAGES} 頁",
                "縮短文字，或少放畫面2 和畫面3。",
            )
        )
    if not fits:
        problems.append(
            Problem(
                "海報",
                "文字太長，一張 A3 放不下",
                f"縮短作品名稱，或「{POSTER_FILE}」裡最長的幾段，再請學生確認。",
            )
        )
    for file, content in files.items():
        if len(content) >= MAX_BYTES:
            fix = (
                "少放畫面2 和畫面3，或把細節很多的圖片換成簡單的圖片。"
                if file == "企劃書.pdf"
                else "已經壓到最低品質。把細節很多的圖片換成簡單的圖片。"
            )
            problems.append(
                Problem(
                    file.partition(".")[0],
                    f"檔案有 {len(content):,} 位元組，要小於 {MAX_BYTES:,} 位元組",
                    fix,
                )
            )
    return files, problems


def _website_text(entry: Entry) -> str:
    parts = []
    for name in ("作品名稱_中文", "作品名稱_英文", "作品說明_中文", "作品說明_英文"):
        text = markup.to_plain(entry.texts.get(name, "")) or EMPTY
        parts.append(f"【{TEXTS[name].label}】\n{text}\n")
    return "\n".join(parts)


def _write_files(
    workspace: Workspace, entry: Entry, files: dict[str, bytes], is_draft: bool
) -> None:
    number = entry.info.get("競賽編號")
    prefix = ("草稿_" if is_draft else "") + (f"{number}_" if number else "")
    paths = workspace.write_outputs(
        NAME, {f"{prefix}{name}": files[name] for name in FILE_ORDER if name in files}
    )
    print("產生的草稿，還不能交件：" if is_draft else "產生的檔案：")
    for path in paths:
        print(f"  {path}")
