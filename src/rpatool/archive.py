"""Core archive reader/writer implementation for Ren'Py RPA containers.

This module defines version handling and the `RenPyArchive` class, which
supports listing, reading, extracting, creating, and mutating `.rpa`/`.rpi`
archives across the supported format variants.
"""

from __future__ import annotations

import codecs
import errno
import os
import pickle
import random
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import BinaryIO


class RPAVersion(Enum):
    """Supported RPA archive versions."""

    RPA1 = 1
    RPA2 = 2
    RPA3 = 3
    RPA3_2 = 3.2

    def __str__(self) -> str:
        if self == RPAVersion.RPA3_2:
            return "3.2"
        return str(self.value)


@dataclass
class FileIndex:
    """Index entry for a file in the archive."""

    offset: int
    length: int
    prefix: bytes = b""


@dataclass
class RenPyArchive:
    """A class for reading and writing Ren'Py archive files.

    Supports RPA-1, RPA-2, RPA-3, and RPA-3.2 formats.

    Example:
        >>> archive = RenPyArchive("game.rpa")
        >>> files = archive.list()
        >>> content = archive.read("script.rpyc")
    """

    _file_path: Path | None = None
    _handle: BinaryIO | None = field(default=None, repr=False)
    _files: dict[str, bytes] = field(default_factory=dict)
    _indexes: dict[str, list[FileIndex]] = field(default_factory=dict)

    version: RPAVersion = RPAVersion.RPA3
    padlength: int = 0
    key: int = 0xDEADBEEF
    verbose: bool = False

    # Magic headers
    RPA2_MAGIC: str = "RPA-2.0 "
    RPA3_MAGIC: str = "RPA-3.0 "
    RPA3_2_MAGIC: str = "RPA-3.2 "

    # Pickle protocol for backward compatibility
    PICKLE_PROTOCOL: int = 2

    def __init__(
        self,
        file: str | Path | None = None,
        *,
        version: RPAVersion | int = RPAVersion.RPA3,
        padlength: int = 0,
        key: int = 0xDEADBEEF,
        verbose: bool = False,
    ) -> None:
        """Initialize the archive.

        Args:
            file: Optional path to an existing archive to load.
            version: RPA version to use when saving (default: RPA3).
            padlength: Maximum padding bytes between files (default: 0).
            key: Obfuscation key for RPA3 archives (default: 0xDEADBEEF).
            verbose: Enable verbose output (default: False).
        """
        self._file_path = None
        self._handle = None
        self._files = {}
        self._indexes = {}
        self.padlength = padlength
        self.key = key
        self.verbose = verbose

        # Handle int version for convenience
        if isinstance(version, int | float):
            self.version = RPAVersion(version)
        else:
            self.version = version

        if file is not None:
            self.load(file)

    def __del__(self) -> None:
        """Clean up file handle on deletion."""
        self.close()

    def __enter__(self) -> RenPyArchive:
        """Context manager entry."""
        return self

    def __exit__(self, *_: object) -> None:
        """Context manager exit."""
        self.close()

    def close(self) -> None:
        """Close the archive file handle."""
        if self._handle is not None:
            self._handle.close()
            self._handle = None

    @property
    def file_path(self) -> Path | None:
        """Get the current archive file path."""
        return self._file_path

    def _detect_version(self) -> RPAVersion:
        """Detect the archive version from magic header."""
        if self._handle is None:
            raise ValueError("No archive file is open")

        self._handle.seek(0)
        try:
            magic = self._handle.readline().decode("utf-8")
        except UnicodeDecodeError as e:
            raise ValueError(
                "The given file is not a valid Ren'Py archive, or uses an unsupported version"
            ) from e

        if magic.startswith(self.RPA3_2_MAGIC):
            return RPAVersion.RPA3_2
        if magic.startswith(self.RPA3_MAGIC):
            return RPAVersion.RPA3
        if magic.startswith(self.RPA2_MAGIC):
            return RPAVersion.RPA2
        if self._file_path is not None and self._file_path.suffix == ".rpi":
            return RPAVersion.RPA1

        raise ValueError(
            "The given file is not a valid Ren'Py archive, or uses an unsupported version"
        )

    def _extract_indexes(self) -> dict[str, list[FileIndex]]:
        """Extract file indexes from the opened archive."""
        if self._handle is None:
            raise ValueError("No archive file is open")

        self._handle.seek(0)
        indexes: dict[str, list[FileIndex]] = {}

        if self.version in (RPAVersion.RPA2, RPAVersion.RPA3, RPAVersion.RPA3_2):
            # Parse metadata from first line
            metadata = self._handle.readline()
            vals = metadata.split()
            offset = int(vals[1], 16)

            # Extract key for RPA3+
            if self.version in (RPAVersion.RPA3, RPAVersion.RPA3_2):
                self.key = 0
                start_idx = 3 if self.version == RPAVersion.RPA3_2 else 2
                for subkey in vals[start_idx:]:
                    self.key ^= int(subkey, 16)

            # Load and decompress indexes
            self._handle.seek(offset)
            contents = codecs.decode(self._handle.read(), "zlib")  # type: ignore[arg-type]
            raw_indexes: dict[str, list[tuple[int, ...]]] = pickle.loads(
                contents, encoding="latin1"
            )

            # Deobfuscate indexes for RPA3+
            if self.version in (RPAVersion.RPA3, RPAVersion.RPA3_2):
                for filename, entries in raw_indexes.items():
                    deobfuscated: list[FileIndex] = []
                    for entry in entries:
                        if len(entry) == 2:
                            deobfuscated.append(
                                FileIndex(
                                    offset=entry[0] ^ self.key,
                                    length=entry[1] ^ self.key,
                                )
                            )
                        else:
                            prefix = entry[2]
                            if isinstance(prefix, str):
                                prefix = prefix.encode("latin1")
                            deobfuscated.append(
                                FileIndex(
                                    offset=entry[0] ^ self.key,
                                    length=entry[1] ^ self.key,
                                    prefix=prefix,
                                )
                            )
                    indexes[filename] = deobfuscated
            else:
                # RPA2 format
                for filename, entries in raw_indexes.items():
                    indexes[filename] = [
                        FileIndex(offset=entry[0], length=entry[1]) for entry in entries
                    ]
        else:
            # RPA1 format
            contents = codecs.decode(self._handle.read(), "zlib")  # type: ignore[arg-type]
            raw_indexes = pickle.loads(contents)
            for filename, entries in raw_indexes.items():
                indexes[filename] = [
                    FileIndex(offset=entry[0], length=entry[1]) for entry in entries
                ]

        return indexes

    def _generate_padding(self) -> bytes:
        """Generate random padding bytes."""
        length = random.randint(1, self.padlength)
        return bytes(random.randint(1, 255) for _ in range(length))

    def _normalize_path(self, filename: str) -> str:
        """Convert filename to archive format (forward slashes, no drive)."""
        normalized = os.path.normpath(filename).replace(os.sep, "/")
        _, normalized = os.path.splitdrive(normalized)
        return normalized

    def _log(self, message: str) -> None:
        """Print verbose message if enabled."""
        if self.verbose:
            print(message)

    def list(self) -> list[str]:
        """List all files in the archive.

        Returns:
            List of filenames in the archive.
        """
        return list(self._indexes.keys()) + list(self._files.keys())

    def has_file(self, filename: str) -> bool:
        """Check if a file exists in the archive.

        Args:
            filename: The filename to check.

        Returns:
            True if the file exists, False otherwise.
        """
        return filename in self._indexes or filename in self._files

    def read(self, filename: str) -> bytes:
        """Read a file from the archive.

        Args:
            filename: The filename to read.

        Returns:
            The file contents as bytes.

        Raises:
            FileNotFoundError: If the file doesn't exist in the archive.
        """
        filename = self._normalize_path(filename)

        # Check internal storage first
        if filename in self._files:
            self._log(f"Reading file {filename} from internal storage...")
            return self._files[filename]

        # Check archive indexes
        if filename in self._indexes:
            if self._handle is None:
                raise FileNotFoundError(
                    errno.ENOENT,
                    f"Archive handle closed, cannot read {filename}",
                )

            index = self._indexes[filename][0]
            self._log(
                f"Reading file {filename} from archive... "
                f"(offset={index.offset}, length={index.length} bytes)"
            )

            self._handle.seek(index.offset)
            data = self._handle.read(index.length - len(index.prefix))
            return index.prefix + data

        raise FileNotFoundError(
            errno.ENOENT,
            f"The requested file {filename} does not exist in the archive",
        )

    def add(self, filename: str, contents: bytes) -> None:
        """Add a file to the archive.

        Args:
            filename: The filename in the archive.
            contents: The file contents as bytes.

        Raises:
            ValueError: If the file already exists in the archive.
        """
        filename = self._normalize_path(filename)

        if filename in self._files or filename in self._indexes:
            raise ValueError(f"File {filename} already exists in archive")

        self._log(f"Adding file {filename} to archive... (length={len(contents)} bytes)")
        self._files[filename] = contents

    def change(self, filename: str, contents: bytes) -> None:
        """Change the contents of an existing file.

        Args:
            filename: The filename to change.
            contents: The new file contents.
        """
        self.remove(filename)
        self.add(filename, contents)

    def remove(self, filename: str) -> None:
        """Remove a file from the archive.

        Args:
            filename: The filename to remove.

        Raises:
            FileNotFoundError: If the file doesn't exist.
        """
        if filename in self._files:
            self._log(f"Removing file {filename} from internal storage...")
            del self._files[filename]
        elif filename in self._indexes:
            self._log(f"Removing file {filename} from archive indexes...")
            del self._indexes[filename]
        else:
            raise FileNotFoundError(
                errno.ENOENT,
                f"The requested file {filename} does not exist in this archive",
            )

    def load(self, filename: str | Path) -> None:
        """Load an archive file.

        Args:
            filename: Path to the archive file.

        Raises:
            FileNotFoundError: If the file doesn't exist.
            ValueError: If the file is not a valid RPA archive.
        """
        self.close()

        self._file_path = Path(filename)
        self._files = {}
        self._handle = self._file_path.open("rb")
        self.version = self._detect_version()
        self._indexes = self._extract_indexes()

    def save(self, filename: str | Path | None = None) -> None:
        """Save the archive to a file.

        Args:
            filename: Output filename. Uses original filename if not specified.

        Raises:
            ValueError: If no filename is available or version not supported for writing.
        """
        if filename is None:
            if self._file_path is None:
                raise ValueError("No target file found for saving archive")
            output = self._file_path
        else:
            output = Path(filename)

        if self.version not in (RPAVersion.RPA2, RPAVersion.RPA3):
            raise ValueError("Saving is only supported for version 2 and 3 archives")

        self._log("Rebuilding archive index...")

        # Merge all files into internal storage
        all_files = dict(self._files)
        for file in list(self._indexes.keys()):
            content = self.read(file)
            del self._indexes[file]
            all_files[file] = content

        # Calculate header offset
        header_offset = 34 if self.version == RPAVersion.RPA3 else 25

        with output.open("wb") as archive:
            archive.seek(header_offset)
            offset = header_offset

            # Write files and build new indexes
            indexes: dict[str, list[tuple[int, int]]] = {}
            self._log("Writing files to archive file...")

            for filepath, content in all_files.items():
                # Add random padding if configured
                if self.padlength > 0:
                    padding = self._generate_padding()
                    archive.write(padding)
                    offset += len(padding)

                archive.write(content)

                # Store index (obfuscated for RPA3)
                if self.version == RPAVersion.RPA3:
                    indexes[filepath] = [(offset ^ self.key, len(content) ^ self.key)]
                else:
                    indexes[filepath] = [(offset, len(content))]

                offset += len(content)

            # Write compressed indexes
            self._log("Writing archive index to archive file...")
            archive.write(
                codecs.encode(pickle.dumps(indexes, self.PICKLE_PROTOCOL), "zlib")  # type: ignore[arg-type]
            )

            # Write header
            self._log(f"Writing header to archive file... (version=RPAv{self.version})")
            archive.seek(0)
            if self.version == RPAVersion.RPA3:
                header = f"{self.RPA3_MAGIC}{offset:016x} {self.key:08x}\n"
            else:
                header = f"{self.RPA2_MAGIC}{offset:016x}\n"
            archive.write(header.encode())

        # Reload the saved archive
        self.load(output)
