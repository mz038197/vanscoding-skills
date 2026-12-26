"""在 repo 的根目錄執行（電腦要有 Chrome）：

uv run --no-project --with pytest --with pillow --with pymupdf --with python-pptx pytest tests/competition-docs
"""

import shutil
from pathlib import Path

import pytest
from helpers import make_complete_project
from rotary_helpers import make_rotary_project


@pytest.fixture(scope="session")
def complete_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    project = tmp_path_factory.mktemp("complete")
    make_complete_project(project)
    return project


@pytest.fixture
def complete_project(complete_template: Path, tmp_path: Path) -> Path:
    project = tmp_path / "我的專案"
    shutil.copytree(complete_template, project)
    return project


@pytest.fixture(scope="session")
def rotary_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    project = tmp_path_factory.mktemp("rotary") / "專案"
    make_rotary_project(project)
    return project


@pytest.fixture
def rotary_project(rotary_template: Path, tmp_path: Path) -> Path:
    project = tmp_path / "我的專案"
    shutil.copytree(rotary_template, project)
    return project
