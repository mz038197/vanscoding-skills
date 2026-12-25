"""建立「比賽文件」資料夾。"""

import subprocess
from pathlib import Path

import pytest
from helpers import run


def is_ignored(project: Path, path: str) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "-q", path], cwd=project, check=False
    )
    return result.returncode == 0


def test_init_creates_the_folder_in_an_empty_project(tmp_path: Path) -> None:
    result = run(tmp_path, "init", "育秀盃")

    assert result.returncode == 0, result.stderr
    assert "比賽文件" in result.stdout
    docs = tmp_path / "比賽文件"
    assert (docs / "圖片").is_dir()
    assert "競賽編號：" in (docs / "育秀盃/基本資料.md").read_text("utf-8")
    assert (docs / "育秀盃/文字/作品動機.md").is_file()
    assert (docs / "育秀盃/圖片說明.md").is_file()
    assert "## 一句話介紹" in (docs / "育秀盃/海報.md").read_text("utf-8")


def test_init_again_keeps_what_the_student_wrote(tmp_path: Path) -> None:
    run(tmp_path, "init", "育秀盃")
    docs = tmp_path / "比賽文件"
    motive = docs / "育秀盃/文字/作品動機.md"
    motive.write_text("我們自己寫的動機", "utf-8")
    info = docs / "育秀盃/基本資料.md"
    info.write_text("隊伍名稱：雲朵實驗隊\n", "utf-8")
    ignore = docs / ".gitignore"
    ignore.write_text("我的筆記.md", "utf-8")
    (docs / "育秀盃/文字/預期結果.md").unlink()

    result = run(tmp_path, "init", "育秀盃")

    assert result.returncode == 0, result.stderr
    assert motive.read_text("utf-8") == "我們自己寫的動機"
    assert info.read_text("utf-8") == "隊伍名稱：雲朵實驗隊\n"
    assert "我的筆記.md" in ignore.read_text("utf-8").splitlines()
    assert (docs / "育秀盃/文字/預期結果.md").is_file()


def test_init_restores_progress_without_touching_the_answers(tmp_path: Path) -> None:
    first = run(tmp_path, "init", "育秀盃")
    docs = tmp_path / "比賽文件"
    assert "進度.md" in first.stdout and "共用答案.md" in first.stdout
    assert "- [ ] 第1題" in (docs / "進度.md").read_text("utf-8")
    answers = docs / "共用答案.md"
    assert "## 第1題" in answers.read_text("utf-8")
    answers.write_text("## 第1題 誰會用這個作品？\n高一學生\n", "utf-8")
    (docs / "進度.md").unlink()

    again = run(tmp_path, "init", "育秀盃")

    assert "進度.md" in again.stdout and "共用答案.md" not in again.stdout
    assert "- [ ] 第1題" in (docs / "進度.md").read_text("utf-8")
    assert answers.read_text("utf-8") == "## 第1題 誰會用這個作品？\n高一學生\n"


@pytest.mark.parametrize("own_ignore", [None, "我的筆記.md"])
def test_names_file_and_pptx_stay_out_of_git(
    tmp_path: Path, own_ignore: str | None
) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    if own_ignore:
        (tmp_path / "比賽文件").mkdir()
        (tmp_path / "比賽文件/.gitignore").write_text(own_ignore, "utf-8")

    run(tmp_path, "init", "育秀盃")

    assert is_ignored(tmp_path, "比賽文件/名字檔.txt")
    assert is_ignored(tmp_path, "比賽文件/老師給的海報.pptx")
    assert is_ignored(tmp_path, "比賽文件/扶輪盃/產生的檔案/海報.PPTX")
    assert not is_ignored(tmp_path, "比賽文件/育秀盃/文字/作品動機.md")


def test_folder_name_taken_by_a_file(tmp_path: Path) -> None:
    (tmp_path / "比賽文件").write_text("筆記", "utf-8")

    result = run(tmp_path, "init", "育秀盃")

    assert result.returncode == 2
    assert "比賽文件" in result.stderr
    assert (tmp_path / "比賽文件").read_text("utf-8") == "筆記"


def test_wrong_command_is_explained_in_chinese(tmp_path: Path) -> None:
    result = run(tmp_path, "build")

    assert result.returncode == 2
    assert "指令" in result.stderr
    assert "make 育秀盃" in result.stderr
