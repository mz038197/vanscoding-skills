"""skill 裝在不同位置時，照 SKILL.md 寫的指令執行。不連網，也不執行 npx。"""

import shlex
import shutil
import subprocess
from pathlib import Path

import pytest
from helpers import REPO

SKILL = REPO / "Teacher/competition-docs"
PLACE = "〈skill 資料夾〉"


def documented_init(folder: str) -> list[str]:
    """SKILL.md 的 init 指令，換掉佔位的文字。"""
    lines = (SKILL / "SKILL.md").read_text("utf-8").splitlines()
    (line,) = [
        line
        for line in lines
        if line.startswith("uv run ") and line.endswith("init 育秀盃")
    ]
    assert PLACE in line
    return [
        part.replace(PLACE, folder)
        for part in shlex.split(line.replace(PLACE, f'"{PLACE}"'))
    ]


@pytest.mark.parametrize(
    "place", [".agents/skills", ".claude/skills", "../家 目錄/.agents/skills"]
)
def test_documented_command_works_where_the_skill_is(
    tmp_path: Path, place: str
) -> None:
    project = tmp_path / "我的 專案"
    project.mkdir()
    installed = (project / place / "competition-docs").resolve()
    shutil.copytree(SKILL, installed, ignore=shutil.ignore_patterns("__pycache__"))
    before = {path for path in installed.rglob("*") if "__pycache__" not in path.parts}
    outside = place.startswith("..")
    folder = installed.as_posix() if outside else f"{place}/competition-docs"

    result = subprocess.run(
        documented_init(folder),
        cwd=project,
        capture_output=True,
        timeout=180,
        check=False,
    )

    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert (project / "比賽文件/進度.md").is_file()
    after = {path for path in installed.rglob("*") if "__pycache__" not in path.parts}
    assert after == before


def test_guides_do_not_fix_the_install_folder() -> None:
    commands = [
        line
        for path in SKILL.rglob("*.md")
        for line in path.read_text("utf-8").splitlines()
        if "competition_docs.py" in line and "uv run " in line
    ]

    assert commands
    assert [line for line in commands if PLACE not in line and "例如" not in line] == []
