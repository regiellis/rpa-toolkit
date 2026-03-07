# rpa-toolkit

[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/License-WTFPL-brightgreen.svg)](./LICENSE)
[![Build Binaries](https://github.com/regiellis/rpa-toolkit/actions/workflows/binary-build.yml/badge.svg)](https://github.com/regiellis/rpa-toolkit/actions/workflows/binary-build.yml)

> [!NOTE]
> I built this tool by standing on prior work in the Ren'Py tooling ecosystem to speed up development and make iteration easier while building and validating an importer pipeline for my narrative game framework.
> It is both a practical utility and a focused testbed for that broader integration effort.

> [!WARNING]
> This tool includes decompilation capabilities for Ren'Py scripts. Only decompile content you own or are explicitly authorized to inspect. You are responsible for complying with local laws, licenses, and project terms.

A modern, feature-rich tool for working with Ren'Py archive (.rpa/.rpi) files and decompiling scripts (.rpyc/.rpymc).

## Features

- **Modern Python 3.12+** - Fully typed, clean codebase
- **Rich CLI** - Beautiful terminal output with progress bars and tree views
- **Full RPA Support** - Read/write RPA v1, v2, v3, and v3.2 formats
- **Script Decompilation** - Convert .rpyc files back to .rpy source code
- **Developer Friendly** - Well-tested, linted, and documented

## Installation

### Using uv (recommended)

```bash
uv pip install rpa-toolkit
```

### Using pip

```bash
pip install rpa-toolkit
```

### From source

```bash
git clone https://github.com/rellis/rpa-toolkit.git
cd rpa-toolkit
uv sync
```

## Usage

### List files in an archive

```bash
rpa-toolkit list game.rpa
rpa-toolkit list /path/to/project/             # Auto-discover archives under game/
rpa-toolkit list /path/to/project/game/        # Auto-discover archives in game/
rpa-toolkit list --tree game.rpa  # Tree view
```

### Extract files

```bash
rpa-toolkit extract game.rpa                    # Extract to archive's directory
rpa-toolkit extract /path/to/project/           # Extract all discovered archives
rpa-toolkit extract -o output/ game.rpa         # Extract to specific directory
rpa-toolkit extract game.rpa script.rpyc        # Extract specific files
```

### Decompile RPYC files

Convert compiled .rpyc/.rpymc files back to .rpy/.rpym source:

```bash
rpa-toolkit decompile script.rpyc               # Decompile a single file
rpa-toolkit decompile /path/to/project/         # Auto-discover .rpyc/.rpymc files
rpa-toolkit decompile game/                     # Decompile all .rpyc in a directory
rpa-toolkit decompile -o output/ scripts/       # Output to specific directory
rpa-toolkit decompile -c script.rpyc            # Overwrite existing files
rpa-toolkit decompile --dump script.rpyc        # Dump AST instead of decompiling
```

### Extract and decompile in one step

Extract an archive and automatically decompile all .rpyc files:

```bash
rpa-toolkit extract-decompile game.rpa          # Extract and decompile to archive's directory
rpa-toolkit extract-decompile /path/to/project/ # Auto-discover and process archives
rpa-toolkit extract-decompile -o output/ game.rpa  # Extract to specific directory
```

### Create a new archive

```bash
rpa-toolkit create game.rpa images/ scripts/    # Create from directories
rpa-toolkit create -2 game.rpa data/            # Create as RPAv2
rpa-toolkit create --key 12345 game.rpa data/   # Custom obfuscation key
```

### Append files to an archive

```bash
rpa-toolkit append game.rpa new_images/
rpa-toolkit append -o game_new.rpa game.rpa extra.rpyc
```

### Delete files from an archive

```bash
rpa-toolkit delete game.rpa unused.rpyc old_image.png
rpa-toolkit delete -o game_clean.rpa game.rpa temp/
```

### Show archive information

```bash
rpa-toolkit info game.rpa
rpa-toolkit info /path/to/project/              # Show info for all discovered archives
```

### File mapping

Files can be mapped to different paths in the archive using `ARCHIVE=REAL` format:

```bash
rpa-toolkit create game.rpa movies=/path/to/movies  # Map local path to archive path
rpa-toolkit extract game.rpa script.rpyc=./local.rpyc  # Extract to specific path
```

## Python API

> [!NOTE]
> The distribution name is `rpa-toolkit`, while the Python import package remains `rpatool` for compatibility.

### Working with archives

```python
from rpatool import RenPyArchive

# Read an archive
with RenPyArchive("game.rpa") as rpa:
    files = rpa.list()
    content = rpa.read("script.rpyc")

# Create a new archive
rpa = RenPyArchive(version=3)
rpa.add("script.rpyc", b"content")
rpa.add("images/logo.png", image_bytes)
rpa.save("new_game.rpa")

# Modify an existing archive
with RenPyArchive("game.rpa") as rpa:
    rpa.remove("old_file.rpyc")
    rpa.add("new_file.rpyc", new_content)
    rpa.save()
```

### Decompiling RPYC files

```python
from rpatool import decompile_rpyc, decompile_rpyc_file, is_rpyc_file
from pathlib import Path

# Decompile from bytes
with open("script.rpyc", "rb") as f:
    result = decompile_rpyc(f.read())

if result.success:
    print(result.source)
else:
    print(f"Error: {result.error}")

# Decompile a file directly
result = decompile_rpyc_file(
    Path("script.rpyc"),
    output_path=Path("script.rpy"),
    overwrite=True
)

# Check if a file is RPYC
if is_rpyc_file("script.rpyc"):
    print("This is an RPYC file")
```

## Development

### Setup

```bash
git clone https://github.com/rellis/rpa-toolkit.git
cd rpa-toolkit
uv sync --all-extras
```

### Running tests

```bash
uv run pytest
uv run pytest -v --cov  # With coverage
```

### Linting and formatting

```bash
uv run ruff check src tests
uv run ruff format src tests
uv run mypy src
```

### Pre-commit hooks

```bash
uv run pre-commit install
uv run pre-commit run --all-files
```

### Building standalone binary

```bash
uv sync --extra build
uv run pyinstaller rpa-toolkit.spec
```

The binary will be created in `dist/rpa-toolkit`.

## Supported Formats

### Archive Formats

| Format | Read | Write | Notes |
|--------|------|-------|-------|
| RPA v1 | Yes | No | Legacy format (.rpi files) |
| RPA v2 | Yes | Yes | Simple format, no obfuscation |
| RPA v3 | Yes | Yes | Obfuscated with XOR key |
| RPA v3.2 | Yes | No | Extended v3 format |

### Script Formats

| Format | Decompile | Notes |
|--------|-----------|-------|
| .rpyc | Yes | Compiled Ren'Py script |
| .rpymc | Yes | Compiled Ren'Py menu script |

## License

rpa-toolkit is licensed under the WTFPL. See the [LICENSE](LICENSE) file for details.

The decompiler module is based on [unrpyc](https://github.com/CensoredUsername/unrpyc), which is MIT licensed.

## Disclaimer

This tool is intended for use with files on which the authors allowed modification of and/or extraction from ONLY. Unpermitted use on files where such consent was not given is highly discouraged and most likely a license violation.

## Credits

- Original RPA format and reference code: [renpytom](https://github.com/renpy/renpy)
- Original rpatool: [Shiz](https://codeberg.org/shiz)
- Decompiler: [CensoredUsername/unrpyc](https://github.com/CensoredUsername/unrpyc)
