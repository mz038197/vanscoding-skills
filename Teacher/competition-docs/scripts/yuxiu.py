"""育秀盃的三個功能裡和比賽有關的部分：確認文字、檢查和產生檔案。"""

import re
import tempfile
from pathlib import Path

import markup
import proposal
from workspace import OUTPUT, Problem, Stop, Workspace, read_problem, read_text
from yuxiu_entry import (
    MAX_BYTES,
    MAX_PAGES,
    NAME,
    TEXTS,
    Entry,
    confirmable_files,
    load,
    text_problems,
)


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
        except ValueError as error:
            problems.append(read_problem(files[name], error))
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
        if name in TEXTS
        for problem in text_problems(name, text)
    ]
    if reminders:
        print("內容已經記錄，但是還有規則沒通過。改完要再確認一次：")
        print_problems(reminders)
    return 0


def print_problems(problems: list[Problem]) -> None:
    for number, problem in enumerate(problems, 1):
        print(f"{number}. {problem}")


def build(workspace: Workspace, write: bool) -> int:
    """檢查全部的規則。write 是 True 時也產生檔案。"""
    entry, problems = load(workspace)
    with tempfile.TemporaryDirectory() as name:
        pdf = Path(name) / "企劃書.pdf"
        try:
            pages = proposal.make_pdf(entry, pdf)
        except Stop:
            if problems:
                print(f"目前有 {len(problems)} 件事要改：")
                print_problems(problems)
            raise
        size = pdf.stat().st_size
        if pages > MAX_PAGES:
            problems.append(
                Problem(
                    "企劃書",
                    f"現在 {pages} 頁，不能超過 {MAX_PAGES} 頁",
                    "縮短文字，或少放畫面2 和畫面3。",
                )
            )
        if size >= MAX_BYTES:
            problems.append(
                Problem(
                    "企劃書",
                    f"檔案有 {size:,} 位元組，要小於 {MAX_BYTES:,} 位元組",
                    "少放畫面2 和畫面3，或把細節很多的圖片換成簡單的圖片。",
                )
            )
        if problems:
            print(f"檢查沒有通過，有 {len(problems)} 件事要改：")
            print_problems(problems)
        else:
            print("檢查全部通過。")
        if write:
            _write_files(workspace, entry, pdf, is_draft=bool(problems))
    return 1 if problems else 0


def _website_text(entry: Entry) -> str:
    empty = "（尚未填寫或尚未確認）"
    parts = []
    for name in ("作品名稱_中文", "作品名稱_英文", "作品說明_中文", "作品說明_英文"):
        text = markup.to_plain(entry.texts.get(name, "")) or empty
        parts.append(f"【{TEXTS[name].label}】\n{text}\n")
    return "\n".join(parts)


def _write_files(workspace: Workspace, entry: Entry, pdf: Path, is_draft: bool) -> None:
    folder = workspace.root / NAME / OUTPUT
    folder.mkdir(exist_ok=True)
    number = entry.info.get("競賽編號")
    prefix = ("草稿_" if is_draft else "") + (f"{number}_" if number else "")
    contents = {
        "企劃書.pdf": pdf.read_bytes(),
        "作品名稱和說明.txt": _website_text(entry).encode(),
    }
    print("產生的草稿，還不能交件：" if is_draft else "產生的檔案：")
    for name, content in contents.items():
        (folder / (prefix + name)).write_bytes(content)
        print(f"  {folder / (prefix + name)}")
    # 刪掉上一次產生的檔案，學生才不會交錯。只刪小程式自己取的檔名。
    old = re.compile(
        r"(草稿_)?([A-Za-z0-9_-]+_)?(" + "|".join(map(re.escape, contents)) + ")"
    )
    for path in folder.iterdir():
        if old.fullmatch(path.name) and path.name not in {prefix + n for n in contents}:
            path.unlink()
