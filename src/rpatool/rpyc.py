"""RPYC file decompilation support for rpa-toolkit.

This module provides functionality to decompile Ren'Py compiled script files
(.rpyc/.rpymc) back to their source form (.rpy/.rpym).

Based on unrpyc by CensoredUsername: https://github.com/CensoredUsername/unrpyc
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field
from io import StringIO
from pathlib import Path
from typing import BinaryIO

from rpatool.decompiler import Options, pprint
from rpatool.decompiler.astdump import pprint as ast_pprint
from rpatool.decompiler.renpycompat import pickle_detect_python2, pickle_safe_loads


@dataclass
class DecompileResult:
    """Result of a decompilation operation."""

    success: bool
    source: str = ""
    error: str | None = None
    warnings: list[str] = field(default_factory=list)


class BadRpycError(Exception):
    """Exception raised when a file is not a valid RPYC file."""

    pass


def is_rpyc_file(path: Path | str) -> bool:
    """Check if a file is an RPYC file based on extension.

    Args:
        path: Path to the file.

    Returns:
        True if the file has an RPYC-related extension.
    """
    path = Path(path)
    return path.suffix.lower() in (".rpyc", ".rpymc")


def get_output_extension(input_path: Path) -> str:
    """Get the appropriate output extension for a decompiled file.

    Args:
        input_path: Path to the input RPYC file.

    Returns:
        The output extension (".rpy" or ".rpym").
    """
    if input_path.suffix.lower() == ".rpymc":
        return ".rpym"
    return ".rpy"


def read_ast_from_bytes(data: bytes) -> tuple[list, list[str]]:
    """Read the AST from RPYC file bytes.

    Args:
        data: Raw bytes from an RPYC file.

    Returns:
        Tuple of (AST statements, warnings list).

    Raises:
        BadRpycError: If the file cannot be parsed.
    """
    warnings: list[str] = []
    is_rpyc_v1 = False

    if not data.startswith(b"RENPY RPC2"):
        # Legacy RPYC v1 format - just a zlib compressed pickle
        contents = data
        is_rpyc_v1 = True
    else:
        # Parse RPYC v2 archive structure
        position = 10
        chunks: dict[int, bytes] = {}

        while position + 12 <= len(data):
            slot, start, length = struct.unpack("III", data[position : position + 12])

            if slot == 0:
                break

            position += 12
            chunks[slot] = data[start : start + length]

        if 1 not in chunks:
            raise BadRpycError(
                f"Unable to find the data slot in the RPYC file. "
                f"File header: {data[:50]!r}"
            )

        contents = chunks[1]

    # Decompress
    try:
        contents = zlib.decompress(contents)
    except zlib.error as e:
        raise BadRpycError(
            f"Failed to decompress RPYC data. The file may be corrupted or obfuscated: {e}"
        ) from None

    # Detect Ren'Py version
    if is_rpyc_v1 or pickle_detect_python2(contents):
        version = "6" if is_rpyc_v1 else "7"
        warnings.append(
            f"This file appears to be from Ren'Py version {version} or earlier. "
            "Decompilation targets Ren'Py 8, so some errors may occur."
        )

    # Unpickle the AST
    try:
        _, stmts = pickle_safe_loads(contents)
    except Exception as e:
        raise BadRpycError(f"Failed to unpickle AST data: {e}") from None

    return stmts, warnings


def read_ast_from_file(file: BinaryIO) -> tuple[list, list[str]]:
    """Read the AST from an RPYC file object.

    Args:
        file: A binary file object opened for reading.

    Returns:
        Tuple of (AST statements, warnings list).

    Raises:
        BadRpycError: If the file cannot be parsed.
    """
    return read_ast_from_bytes(file.read())


def decompile_ast(ast: list, init_offset: bool = True) -> str:
    """Decompile an AST to Ren'Py script source.

    Args:
        ast: The AST statements to decompile.
        init_offset: Whether to try to detect and use init offset.

    Returns:
        The decompiled source code as a string.
    """
    out_file = StringIO()
    options = Options(init_offset=init_offset)
    pprint(out_file, ast, options)
    return out_file.getvalue()


def dump_ast(ast: list, comparable: bool = False, no_pyexpr: bool = False) -> str:
    """Dump the AST in a readable format.

    Args:
        ast: The AST statements to dump.
        comparable: Remove differences that don't affect code.
        no_pyexpr: Disable special PyExpr handling.

    Returns:
        The AST dump as a string.
    """
    out_file = StringIO()
    ast_pprint(out_file, ast, comparable=comparable, no_pyexpr=no_pyexpr)
    return out_file.getvalue()


def decompile_rpyc(
    data: bytes,
    *,
    dump: bool = False,
    init_offset: bool = True,
    comparable: bool = False,
    no_pyexpr: bool = False,
) -> DecompileResult:
    """Decompile RPYC file bytes to source code.

    Args:
        data: Raw bytes from an RPYC file.
        dump: If True, dump AST instead of decompiling.
        init_offset: Whether to try to detect and use init offset.
        comparable: For dump mode, remove non-essential differences.
        no_pyexpr: For dump mode, disable special PyExpr handling.

    Returns:
        DecompileResult with the decompiled source or error.
    """
    try:
        ast, warnings = read_ast_from_bytes(data)

        if dump:
            source = dump_ast(ast, comparable=comparable, no_pyexpr=no_pyexpr)
        else:
            source = decompile_ast(ast, init_offset=init_offset)

        return DecompileResult(success=True, source=source, warnings=warnings)

    except BadRpycError as e:
        return DecompileResult(success=False, error=str(e))
    except Exception as e:
        return DecompileResult(success=False, error=f"Decompilation failed: {e}")


def decompile_rpyc_file(
    input_path: Path,
    output_path: Path | None = None,
    *,
    overwrite: bool = False,
    dump: bool = False,
    init_offset: bool = True,
) -> DecompileResult:
    """Decompile an RPYC file to an RPY file.

    Args:
        input_path: Path to the RPYC file.
        output_path: Path to the output file. If None, uses same name with .rpy extension.
        overwrite: Whether to overwrite existing output files.
        dump: If True, dump AST instead of decompiling.
        init_offset: Whether to try to detect and use init offset.

    Returns:
        DecompileResult with success status and any warnings/errors.
    """
    input_path = Path(input_path)

    # Determine output path
    if output_path is None:
        ext = ".txt" if dump else get_output_extension(input_path)
        output_path = input_path.with_suffix(ext)
    else:
        output_path = Path(output_path)

    # Check if output exists
    if not overwrite and output_path.exists():
        return DecompileResult(
            success=False, error=f"Output file already exists: {output_path}"
        )

    # Read and decompile
    try:
        data = input_path.read_bytes()
    except OSError as e:
        return DecompileResult(success=False, error=f"Failed to read file: {e}")

    result = decompile_rpyc(data, dump=dump, init_offset=init_offset)

    if result.success:
        try:
            output_path.write_text(result.source, encoding="utf-8")
        except OSError as e:
            return DecompileResult(success=False, error=f"Failed to write output: {e}")

    return result
