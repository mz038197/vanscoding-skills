import shutil
from pathlib import Path

import pytest
from helpers import make_complete_project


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
