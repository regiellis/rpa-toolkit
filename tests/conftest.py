"""Shared pytest fixtures used across archive and CLI test modules.

Fixtures in this module create temporary workspaces, sample file payloads, and
ready-to-use RPA archives to keep tests deterministic and concise.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Generator


@pytest.fixture
def temp_dir() -> Generator[Path, None, None]:
    """Create a temporary directory for tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_files(temp_dir: Path) -> dict[str, bytes]:
    """Create sample files for testing."""
    files = {
        "script.rpyc": b"RenPy script content here",
        "images/logo.png": b"\x89PNG\r\n\x1a\n" + b"\x00" * 100,
        "audio/music.ogg": b"OggS" + b"\x00" * 200,
        "data/save.json": b'{"player": "test", "level": 1}',
    }

    for filepath, content in files.items():
        full_path = temp_dir / filepath
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_bytes(content)

    return files


@pytest.fixture
def sample_rpa2(temp_dir: Path, sample_files: dict[str, bytes]) -> Path:
    """Create a sample RPA2 archive."""
    from rpatool.archive import RenPyArchive, RPAVersion

    archive_path = temp_dir / "test_v2.rpa"
    rpa = RenPyArchive(version=RPAVersion.RPA2)

    for filepath, content in sample_files.items():
        rpa.add(filepath, content)

    rpa.save(archive_path)
    return archive_path


@pytest.fixture
def sample_rpa3(temp_dir: Path, sample_files: dict[str, bytes]) -> Path:
    """Create a sample RPA3 archive."""
    from rpatool.archive import RenPyArchive, RPAVersion

    archive_path = temp_dir / "test_v3.rpa"
    rpa = RenPyArchive(version=RPAVersion.RPA3)

    for filepath, content in sample_files.items():
        rpa.add(filepath, content)

    rpa.save(archive_path)
    return archive_path
