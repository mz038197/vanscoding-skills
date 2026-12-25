# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=11,<13", "pypdf>=5,<7", "python-pptx>=1,<2"]
# ///
"""比賽文件的小程式：建立資料夾（init）、產生檔案（make）、檢查（check）。

結束碼：0 是完成或通過，1 是檢查沒通過，2 是不能執行。
"""

import argparse
import sys
import warnings
from pathlib import Path
from typing import NoReturn

from PIL import Image

sys.dont_write_bytecode = True  # 不在學生的 skill 資料夾裡留下 __pycache__

import rotary
import rotary_entry
import yuxiu
import yuxiu_entry
from names import Names
from workspace import FOLDER_NAME, Stop, Workspace

USAGE = """\
請先到專案的資料夾，再執行：
  uv run <這個小程式> init 育秀盃                      建立「比賽文件」資料夾
  uv run <這個小程式> check 育秀盃                     檢查
  uv run <這個小程式> check 育秀盃 --confirm 作品動機  學生看過並同意後，記錄這段文字已確認
  uv run <這個小程式> make 育秀盃                      產生檔案
扶輪盃時，把「育秀盃」換成「扶輪盃」。可以確認的名稱不一樣，例如「研究題目」。"""
COMPETITIONS = {yuxiu_entry.NAME: yuxiu, rotary_entry.NAME: rotary}


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise Stop(f"指令寫錯了。\n{USAGE}")

    def format_help(self) -> str:
        return USAGE + "\n"


def parse_arguments() -> argparse.Namespace:
    parser = Parser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "make", "check"):
        command = commands.add_parser(name)
        command.add_argument("competition", choices=list(COMPETITIONS))
        if name == "check":
            command.add_argument("--confirm", nargs="+", metavar="名稱")
    return parser.parse_args()


def init(workspace: Workspace, competition: str) -> int:
    if competition == rotary_entry.NAME:
        # 扶輪盃直接填主辦的 pptx，沒有「產生的檔案」。
        templates = rotary_entry.templates()
        created = workspace.create(competition, templates, has_outputs=False)
    else:
        created = workspace.create(competition, yuxiu_entry.templates())
    print(
        f"「{FOLDER_NAME}」資料夾在：{Names(workspace.root).quote(str(workspace.root))}"
    )
    if created:
        print("新建立的檔案：")
        print("\n".join(f"  {name}" for name in created))
    else:
        print("檔案都已經有了，你寫的內容沒有改。")
    return 0


def main() -> int:
    arguments = parse_arguments()
    workspace = Workspace(Path.cwd())
    if arguments.command == "init":
        return init(workspace, arguments.competition)
    workspace.require(arguments.competition)
    competition = COMPETITIONS[arguments.competition]
    if arguments.command == "check" and arguments.confirm:
        return competition.confirm(workspace, arguments.confirm)
    return competition.build(workspace, write=arguments.command == "make")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    # 很大的圖片只是會縮小，不用給學生看 Pillow 的英文警告。
    warnings.simplefilter("ignore", Image.DecompressionBombWarning)
    try:
        sys.exit(main())
    except Stop as stop:
        print(stop, file=sys.stderr)
        sys.exit(2)
    except OSError as error:
        if str(error.filename).lower().endswith(".pptx"):
            # 學生的檔名可能有學校或組別。
            what = f"不能讀或寫「{FOLDER_NAME}」裡的 pptx。"
        else:
            names = Names(Path.cwd() / FOLDER_NAME)
            what = f"不能讀或寫這個檔案：{names.quote(str(error.filename))}"
        print(
            f"{what}\n請先關掉正在使用它的程式，再執行一次。",
            file=sys.stderr,
        )
        sys.exit(2)
