"""所有測試都只從命令列執行小程式，再看產生的檔案、訊息和結束碼。"""

import os
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[2]
PROGRAM = REPO / "Teacher/competition-docs/scripts/competition_docs.py"
FIXTURE = Path(__file__).parent / "fixtures/complete"
CONFIRM_ALL = [
    "作品名稱_中文",
    "作品名稱_英文",
    "作品說明_中文",
    "作品說明_英文",
    "作品動機",
    "執行計劃",
    "功能介紹",
    "預期結果",
    "其它競賽",
    "圖片說明",
]


def run(project: Path, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["uv", "run", "--quiet", str(PROGRAM), *args],
        cwd=project,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=180,
        check=False,
    )
    assert "Traceback" not in result.stderr, result.stderr
    return result


def confirm(project: Path, *names: str) -> None:
    result = run(project, "check", "育秀盃", "--confirm", *names)
    assert result.returncode == 0, result.stdout + result.stderr


def draw_picture(path: Path, size: tuple[int, int], color: str) -> None:
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    width, height = size
    for row in range(3):
        top = height * (row * 3 + 1) // 10
        draw.rounded_rectangle(
            (width // 10, top, width * 9 // 10, top + height // 5), 20, fill=color
        )
    image.save(path)


def make_complete_project(project: Path) -> None:
    """虛構的完整作品：每一段文字都確認過。"""
    assert run(project, "init", "育秀盃").returncode == 0
    docs = project / "比賽文件"
    shutil.copytree(FIXTURE, docs, dirs_exist_ok=True)
    pictures = docs / "圖片"
    draw_picture(pictures / "架構圖.png", (1600, 700), "#7aa6c2")
    draw_picture(pictures / "拍照畫面.png", (900, 1600), "#e2a15b")
    draw_picture(pictures / "地圖畫面.png", (900, 1600), "#79b791")
    draw_picture(pictures / "作品圖一.png", (1600, 1131), "#b18ac2")
    draw_picture(pictures / "作品圖二.png", (1131, 1600), "#c2807a")
    confirm(project, *CONFIRM_ALL)
