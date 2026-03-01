"""Unit tests for archive format support and mutation workflows.

The suite validates version parsing, archive creation, CRUD operations on file
entries, persistence round-trips, context manager semantics, and edge cases.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from rpatool.archive import RenPyArchive, RPAVersion


class TestRPAVersion:
    """Tests for RPAVersion enum."""

    def test_version_string_representation(self):
        assert str(RPAVersion.RPA1) == "1"
        assert str(RPAVersion.RPA2) == "2"
        assert str(RPAVersion.RPA3) == "3"
        assert str(RPAVersion.RPA3_2) == "3.2"


class TestRenPyArchiveCreation:
    """Tests for creating RenPyArchive instances."""

    def test_create_empty_archive(self):
        rpa = RenPyArchive()
        assert rpa.list() == []
        assert rpa.version == RPAVersion.RPA3

    def test_create_with_version(self):
        rpa = RenPyArchive(version=RPAVersion.RPA2)
        assert rpa.version == RPAVersion.RPA2

    def test_create_with_int_version(self):
        rpa = RenPyArchive(version=2)
        assert rpa.version == RPAVersion.RPA2

    def test_create_with_custom_key(self):
        rpa = RenPyArchive(key=0x12345678)
        assert rpa.key == 0x12345678

    def test_create_with_padding(self):
        rpa = RenPyArchive(padlength=32)
        assert rpa.padlength == 32


class TestRenPyArchiveFileOperations:
    """Tests for file operations in RenPyArchive."""

    def test_add_file(self):
        rpa = RenPyArchive()
        rpa.add("test.txt", b"Hello, World!")

        assert rpa.has_file("test.txt")
        assert "test.txt" in rpa.list()

    def test_add_duplicate_file_raises(self):
        rpa = RenPyArchive()
        rpa.add("test.txt", b"content")

        with pytest.raises(ValueError, match="already exists"):
            rpa.add("test.txt", b"other content")

    def test_read_added_file(self):
        rpa = RenPyArchive()
        content = b"Hello, World!"
        rpa.add("test.txt", content)

        assert rpa.read("test.txt") == content

    def test_read_nonexistent_file_raises(self):
        rpa = RenPyArchive()

        with pytest.raises(FileNotFoundError):
            rpa.read("nonexistent.txt")

    def test_remove_file(self):
        rpa = RenPyArchive()
        rpa.add("test.txt", b"content")
        rpa.remove("test.txt")

        assert not rpa.has_file("test.txt")
        assert "test.txt" not in rpa.list()

    def test_remove_nonexistent_file_raises(self):
        rpa = RenPyArchive()

        with pytest.raises(FileNotFoundError):
            rpa.remove("nonexistent.txt")

    def test_change_file(self):
        rpa = RenPyArchive()
        rpa.add("test.txt", b"original")
        rpa.change("test.txt", b"modified")

        assert rpa.read("test.txt") == b"modified"

    def test_path_normalization(self):
        rpa = RenPyArchive()
        rpa.add("dir/subdir/file.txt", b"content")

        # Should normalize paths
        assert rpa.has_file("dir/subdir/file.txt")


class TestRenPyArchiveSaveLoad:
    """Tests for saving and loading archives."""

    def test_save_and_load_rpa2(self, temp_dir: Path):
        archive_path = temp_dir / "test.rpa"

        # Create and save
        rpa = RenPyArchive(version=RPAVersion.RPA2)
        rpa.add("file1.txt", b"content1")
        rpa.add("file2.txt", b"content2")
        rpa.save(archive_path)

        # Load and verify
        loaded = RenPyArchive(archive_path)
        assert loaded.version == RPAVersion.RPA2
        assert sorted(loaded.list()) == ["file1.txt", "file2.txt"]
        assert loaded.read("file1.txt") == b"content1"
        assert loaded.read("file2.txt") == b"content2"

    def test_save_and_load_rpa3(self, temp_dir: Path):
        archive_path = temp_dir / "test.rpa"

        # Create and save with custom key
        rpa = RenPyArchive(version=RPAVersion.RPA3, key=0x12345678)
        rpa.add("script.rpyc", b"script content")
        rpa.add("image.png", b"\x89PNG" + b"\x00" * 50)
        rpa.save(archive_path)

        # Load and verify
        loaded = RenPyArchive(archive_path)
        assert loaded.version == RPAVersion.RPA3
        assert loaded.read("script.rpyc") == b"script content"

    def test_save_without_filename_raises(self):
        rpa = RenPyArchive()
        rpa.add("test.txt", b"content")

        with pytest.raises(ValueError, match="No target file"):
            rpa.save()

    def test_save_unsupported_version_raises(self, temp_dir: Path):
        archive_path = temp_dir / "test.rpa"
        rpa = RenPyArchive(version=RPAVersion.RPA1)
        rpa.add("test.txt", b"content")

        with pytest.raises(ValueError, match="only supported for version 2 and 3"):
            rpa.save(archive_path)

    def test_load_preserves_content(self, sample_rpa3: Path, sample_files: dict[str, bytes]):
        rpa = RenPyArchive(sample_rpa3)

        for filepath, expected_content in sample_files.items():
            assert rpa.read(filepath) == expected_content


class TestRenPyArchiveContextManager:
    """Tests for context manager support."""

    def test_context_manager(self, temp_dir: Path):
        archive_path = temp_dir / "test.rpa"

        # Create archive
        rpa = RenPyArchive(version=RPAVersion.RPA3)
        rpa.add("test.txt", b"content")
        rpa.save(archive_path)

        # Use as context manager
        with RenPyArchive(archive_path) as loaded:
            assert loaded.has_file("test.txt")
            content = loaded.read("test.txt")

        assert content == b"content"


class TestRenPyArchiveWithPadding:
    """Tests for archives with padding."""

    def test_save_with_padding(self, temp_dir: Path):
        archive_path = temp_dir / "padded.rpa"

        rpa = RenPyArchive(version=RPAVersion.RPA3, padlength=32)
        rpa.add("file1.txt", b"content1")
        rpa.add("file2.txt", b"content2")
        rpa.save(archive_path)

        # Verify content is preserved
        loaded = RenPyArchive(archive_path)
        assert loaded.read("file1.txt") == b"content1"
        assert loaded.read("file2.txt") == b"content2"


class TestRenPyArchiveEdgeCases:
    """Tests for edge cases and special scenarios."""

    def test_empty_file(self, temp_dir: Path):
        archive_path = temp_dir / "test.rpa"

        rpa = RenPyArchive()
        rpa.add("empty.txt", b"")
        rpa.save(archive_path)

        loaded = RenPyArchive(archive_path)
        assert loaded.read("empty.txt") == b""

    def test_binary_content(self, temp_dir: Path):
        archive_path = temp_dir / "test.rpa"

        # All possible byte values
        binary_content = bytes(range(256))

        rpa = RenPyArchive()
        rpa.add("binary.bin", binary_content)
        rpa.save(archive_path)

        loaded = RenPyArchive(archive_path)
        assert loaded.read("binary.bin") == binary_content

    def test_unicode_filename(self, temp_dir: Path):
        archive_path = temp_dir / "test.rpa"

        rpa = RenPyArchive()
        rpa.add("data/\u65e5\u672c\u8a9e.txt", b"Japanese filename")
        rpa.save(archive_path)

        loaded = RenPyArchive(archive_path)
        assert loaded.has_file("data/\u65e5\u672c\u8a9e.txt")

    def test_large_file(self, temp_dir: Path):
        archive_path = temp_dir / "test.rpa"

        # 1MB of data
        large_content = b"x" * (1024 * 1024)

        rpa = RenPyArchive()
        rpa.add("large.bin", large_content)
        rpa.save(archive_path)

        loaded = RenPyArchive(archive_path)
        assert loaded.read("large.bin") == large_content

    def test_many_files(self, temp_dir: Path):
        archive_path = temp_dir / "test.rpa"

        rpa = RenPyArchive()
        file_count = 100

        for i in range(file_count):
            rpa.add(f"file_{i:03d}.txt", f"content {i}".encode())

        rpa.save(archive_path)

        loaded = RenPyArchive(archive_path)
        assert len(loaded.list()) == file_count
