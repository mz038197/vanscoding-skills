# /// script
# requires-python = ">=3.10"
# ///
"""把 competition-docs 打包成學生下載的 zip。

uv run scripts/package_competition_docs.py

產生 dist/competition-docs.zip（不進 git）。在專案的資料夾解壓縮後，skill 在
.agents/skills/competition-docs/。內容是 HEAD 裡 commit 過的 skill 檔案。
"""

import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parents[1]
SKILL = "Teacher/competition-docs"
PREFIX = ".agents/skills/competition-docs/"
OUTPUT = REPO / "dist/competition-docs.zip"
SAFE_PART = re.compile(r"[A-Za-z0-9._-]*[A-Za-z0-9_-]")


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", "-c", "core.quotePath=false", *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode:
        sys.exit(f"git 不能執行：{result.stderr.strip()}")
    return result.stdout


def is_safe(name: str) -> bool:
    """Windows 內建的解壓縮在每台電腦都能建立這個檔名。"""
    return all(SAFE_PART.fullmatch(part) for part in PurePosixPath(name).parts)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    changed = git("diff", "--name-only", "HEAD", "--", SKILL)
    if changed:
        sys.exit(f"這些檔案還沒 commit，先 commit 再打包：\n{changed}")
    names = git("ls-tree", "-r", "--name-only", f"HEAD:{SKILL}").splitlines()
    unsafe = [name for name in names if not is_safe(name)]
    if unsafe:
        sys.exit("這些檔名請改用英文字母、數字、「.」、「-」和「_」：\n" + "\n".join(unsafe))
    OUTPUT.parent.mkdir(exist_ok=True)
    # core.autocrlf=false：不管在哪台電腦打包，檔案內容都和 git 裡一樣。
    git(
        "-c",
        "core.autocrlf=false",
        "archive",
        "--format=zip",
        f"--prefix={PREFIX}",
        f"--output={OUTPUT}",
        f"HEAD:{SKILL}",
    )
    print(f"已產生 {OUTPUT}（{len(names)} 個檔案）")


if __name__ == "__main__":
    main()
