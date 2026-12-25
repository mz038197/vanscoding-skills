"""把 skill 打包成 zip。只從打包指令的命令列執行，再看產生的 zip。"""

import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest
from helpers import REPO

SCRIPT = "scripts/package_competition_docs.py"
SKILL = "Teacher/competition-docs"
ROOT = ".agents/skills/competition-docs/"


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.com", *args],
        cwd=repo,
        check=True,
        capture_output=True,
    )


def package(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["uv", "run", "--quiet", SCRIPT],
        cwd=repo,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
        check=False,
    )


def write(repo: Path, name: str, text: str = "內容\n") -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8", newline="\n")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """有打包指令和一個小 skill 的 repo。"""
    root = tmp_path / "repo"
    write(root, f"{SKILL}/SKILL.md", "說明\n")
    write(root, f"{SKILL}/scripts/run.py", "print(1)\n")
    write(root, "tests/competition-docs/test_a.py")
    write(root, ".gitignore", "dist/\n__pycache__/\n")
    (root / "scripts").mkdir()
    shutil.copy(REPO / SCRIPT, root / SCRIPT)
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-qm", "start")
    return root


def test_zip_has_only_the_committed_skill_files(repo: Path) -> None:
    write(repo, f"{SKILL}/scripts/__pycache__/run.pyc")
    write(repo, f"{SKILL}/比賽文件/名字檔.txt")

    result = package(repo)

    assert result.returncode == 0, result.stderr
    assert "competition-docs.zip" in result.stdout
    with zipfile.ZipFile(repo / "dist/competition-docs.zip") as archive:
        files = {name for name in archive.namelist() if not name.endswith("/")}
        assert files == {f"{ROOT}SKILL.md", f"{ROOT}scripts/run.py"}
        assert archive.read(f"{ROOT}SKILL.md") == "說明\n".encode()


def test_uncommitted_changes_stop_the_packaging(repo: Path) -> None:
    write(repo, f"{SKILL}/SKILL.md", "還沒 commit\n")

    result = package(repo)

    assert result.returncode == 1
    assert "SKILL.md" in result.stderr
    assert "commit" in result.stderr
    assert not (repo / "dist/competition-docs.zip").exists()


@pytest.mark.parametrize("name", ["說明.md", "a b.md"])
def test_names_that_windows_may_not_unpack_stop_the_packaging(
    repo: Path, name: str
) -> None:
    write(repo, f"{SKILL}/{name}")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "name")

    result = package(repo)

    assert result.returncode == 1
    assert name in result.stderr


def test_the_real_zip_runs_in_a_student_project(tmp_path: Path) -> None:
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(REPO), str(clone))
    shutil.copy(REPO / SCRIPT, clone / SCRIPT)
    assert package(clone).returncode == 0
    project = tmp_path / "我的 專案"
    shutil.unpack_archive(clone / "dist/competition-docs.zip", project)

    result = subprocess.run(
        [
            "uv",
            "run",
            "--quiet",
            f"{ROOT}scripts/competition_docs.py",
            "init",
            "育秀盃",
        ],
        cwd=project,
        capture_output=True,
        timeout=180,
        check=False,
    )

    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert {path.name for path in project.iterdir()} == {".agents", "比賽文件"}
    assert (project / f"{ROOT}SKILL.md").is_file()
