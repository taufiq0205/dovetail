import shutil
from pathlib import Path

import pytest

from dovetail.settings import WORKSPACE_ROOT


@pytest.fixture
def tmp_data_dir(tmp_path: Path) -> Path:
    """A temporary data dir seeded with a copy of data/scenario/."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    shutil.copytree(WORKSPACE_ROOT / "data" / "scenario", data_dir / "scenario")
    return data_dir
