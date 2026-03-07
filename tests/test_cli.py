"""CLI integration tests covering user-facing command behavior.

These tests exercise Typer command wiring, option handling, and output for the
major archive management commands exposed by the CLI module.
"""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from rpatool.cli import app

runner = CliRunner()


def build_project_with_archives(temp_dir: Path, archive_names: list[str]) -> Path:
    """Create a Ren'Py-like project layout with archives under `game/`."""
    from rpatool.archive import RenPyArchive

    project_dir = temp_dir / "project"
    game_dir = project_dir / "game"
    game_dir.mkdir(parents=True, exist_ok=True)

    for archive_name in archive_names:
        archive_path = game_dir / archive_name
        rpa = RenPyArchive()
        rpa.add("script.rpyc", b"RenPy script content here")
        rpa.add("images/logo.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
        rpa.save(archive_path)

    return project_dir


def build_project_with_appledouble_archive(temp_dir: Path) -> Path:
    """Create a project layout containing a macOS AppleDouble sidecar archive file."""
    project_dir = build_project_with_archives(temp_dir, ["scripts.rpa"])
    sidecar = project_dir / "game" / "._scripts.rpa"
    sidecar.write_bytes(b"\x00\x05\x16\x07appledouble-sidecar")
    return project_dir


class TestCLIVersion:
    """Tests for version command."""

    def test_version_flag(self):
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert "rpa-toolkit" in result.output
        assert "3.0.0" in result.output


class TestCLIList:
    """Tests for list command."""

    def test_list_archive(self, sample_rpa3: Path):
        result = runner.invoke(app, ["list", str(sample_rpa3)])
        assert result.exit_code == 0
        assert "script.rpyc" in result.output

    def test_list_archive_tree(self, sample_rpa3: Path):
        result = runner.invoke(app, ["list", "--tree", str(sample_rpa3)])
        assert result.exit_code == 0
        assert "images" in result.output
        assert "audio" in result.output

    def test_list_project_directory_discovers_game_archives(self, temp_dir: Path):
        project_dir = build_project_with_archives(temp_dir, ["scripts.rpa", "images.rpa"])

        result = runner.invoke(app, ["list", str(project_dir)])

        assert result.exit_code == 0
        assert "Contents of scripts.rpa" in result.output
        assert "Contents of images.rpa" in result.output

    def test_list_project_directory_ignores_appledouble_archives(self, temp_dir: Path):
        project_dir = build_project_with_appledouble_archive(temp_dir)

        result = runner.invoke(app, ["list", str(project_dir)])

        assert result.exit_code == 0
        assert "Contents of scripts.rpa" in result.output
        assert "not a valid ren'py archive" not in result.output.lower()

    def test_list_nonexistent_archive(self, temp_dir: Path):
        result = runner.invoke(app, ["list", str(temp_dir / "nonexistent.rpa")])
        assert result.exit_code == 1
        assert "not found" in result.output.lower()

    def test_list_invalid_binary_file_reports_archive_error(self, temp_dir: Path):
        invalid_file = temp_dir / "game.rpa"
        invalid_file.write_bytes(b"\xb0not-a-valid-archive")

        result = runner.invoke(app, ["list", str(invalid_file)])

        assert result.exit_code == 1
        assert "not a valid ren'py archive" in result.output.lower()


class TestCLIExtract:
    """Tests for extract command."""

    def test_extract_all(self, sample_rpa3: Path, temp_dir: Path):
        output_dir = temp_dir / "extracted"
        result = runner.invoke(app, ["extract", str(sample_rpa3), "-o", str(output_dir)])
        assert result.exit_code == 0
        assert (output_dir / "script.rpyc").exists()
        assert (output_dir / "images" / "logo.png").exists()

    def test_extract_specific_files(
        self, sample_rpa3: Path, temp_dir: Path, sample_files: dict[str, bytes]
    ):
        output_dir = temp_dir / "extracted"
        result = runner.invoke(
            app,
            ["extract", str(sample_rpa3), "script.rpyc", "-o", str(output_dir)],
        )
        assert result.exit_code == 0
        assert (output_dir / "script.rpyc").exists()
        assert (output_dir / "script.rpyc").read_bytes() == sample_files["script.rpyc"]

    def test_extract_project_directory_discovers_archives(self, temp_dir: Path):
        project_dir = build_project_with_archives(temp_dir, ["scripts.rpa", "images.rpa"])
        output_dir = temp_dir / "out"

        result = runner.invoke(app, ["extract", str(project_dir), "-o", str(output_dir)])

        assert result.exit_code == 0
        assert (output_dir / "scripts" / "script.rpyc").exists()
        assert (output_dir / "images" / "images" / "logo.png").exists()


class TestCLICreate:
    """Tests for create command."""

    def test_create_archive(self, temp_dir: Path, sample_files: dict[str, bytes]):
        # Create source files
        src_dir = temp_dir / "src"
        for filepath, content in sample_files.items():
            full_path = src_dir / filepath
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_bytes(content)

        archive_path = temp_dir / "new.rpa"
        result = runner.invoke(app, ["create", str(archive_path), str(src_dir)])
        assert result.exit_code == 0
        assert archive_path.exists()

    def test_create_archive_v2(self, temp_dir: Path):
        src_file = temp_dir / "test.txt"
        src_file.write_bytes(b"test content")

        archive_path = temp_dir / "new.rpa"
        result = runner.invoke(app, ["create", "-2", str(archive_path), str(src_file)])
        assert result.exit_code == 0
        assert archive_path.exists()


class TestCLIAppend:
    """Tests for append command."""

    def test_append_file(self, sample_rpa3: Path, temp_dir: Path):
        new_file = temp_dir / "new.txt"
        new_file.write_bytes(b"new content")

        # Use archive=real mapping to set the archive path
        result = runner.invoke(app, ["append", str(sample_rpa3), f"new.txt={new_file}"])
        assert result.exit_code == 0

        # Verify file was added
        from rpatool.archive import RenPyArchive

        with RenPyArchive(sample_rpa3) as rpa:
            assert rpa.has_file("new.txt")


class TestCLIDelete:
    """Tests for delete command."""

    def test_delete_file(self, sample_rpa3: Path):
        result = runner.invoke(app, ["delete", str(sample_rpa3), "script.rpyc"])
        assert result.exit_code == 0

        # Verify file was deleted
        from rpatool.archive import RenPyArchive

        with RenPyArchive(sample_rpa3) as rpa:
            assert not rpa.has_file("script.rpyc")


class TestCLIInfo:
    """Tests for info command."""

    def test_info_archive(self, sample_rpa3: Path):
        result = runner.invoke(app, ["info", str(sample_rpa3)])
        assert result.exit_code == 0
        assert "RPA" in result.output
        assert "File Count" in result.output

    def test_info_project_directory_discovers_archives(self, temp_dir: Path):
        project_dir = build_project_with_archives(temp_dir, ["scripts.rpa", "images.rpa"])

        result = runner.invoke(app, ["info", str(project_dir)])

        assert result.exit_code == 0
        assert "Archive Information: scripts.rpa" in result.output
        assert "Archive Information: images.rpa" in result.output
