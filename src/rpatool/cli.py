"""Command-line interface for archive and script tooling in rpa-toolkit.

The CLI exposes high-level archive operations (list/extract/create/append/
delete/info) and script operations (decompile, extract-decompile), with rich
terminal rendering, progress reporting, and structured error handling.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich import print as rprint
from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich.table import Table
from rich.tree import Tree

from rpatool import __version__
from rpatool.archive import RenPyArchive, RPAVersion

# Initialize Typer app
app = typer.Typer(
    name="rpa-toolkit",
    help="A modern tool for working with Ren'Py archive (.rpa/.rpi) files.",
    add_completion=False,
    rich_markup_mode="rich",
    no_args_is_help=True,
)

console = Console()
err_console = Console(stderr=True)

ARCHIVE_SUFFIXES = {".rpa", ".rpi"}
SCRIPT_SUFFIXES = {".rpyc", ".rpymc"}


def version_callback(value: bool) -> None:
    """Print version and exit."""
    if value:
        rprint(
            Panel(
                f"[bold cyan]rpa-toolkit[/] v{__version__}\n[dim]A modern tool for Ren'Py archives[/]",
                border_style="cyan",
            )
        )
        raise typer.Exit()


def parse_file_mapping(file_arg: str) -> tuple[str, str]:
    """Parse ARCHIVE=REAL file mapping.

    Args:
        file_arg: File argument, optionally in ARCHIVE=REAL format.

    Returns:
        Tuple of (archive_path, real_path).
    """
    if "=" in file_arg:
        archive_path, real_path = file_arg.split("=", 1)
        return archive_path, real_path
    return file_arg, file_arg


def get_rpa_version(two: bool) -> RPAVersion:
    """Determine RPA version from flags."""
    if two:
        return RPAVersion.RPA2
    return RPAVersion.RPA3


def normalize_project_search_root(path: Path) -> Path:
    """Prefer a Ren'Py project's game directory when a project root is provided."""
    if path.is_dir():
        game_dir = path / "game"
        if game_dir.is_dir():
            return game_dir
    return path


def discover_matching_files(path: Path, suffixes: set[str]) -> list[Path]:
    """Resolve a file or directory into matching files.

    File inputs are validated directly. Directory inputs are searched recursively,
    with Ren'Py project roots normalized to their `game/` directory first.
    """
    if path.is_file():
        if path.suffix.lower() not in suffixes:
            raise ValueError(f"Unsupported file type: {path}")
        return [path]

    if not path.exists():
        raise FileNotFoundError(path)

    search_root = normalize_project_search_root(path)
    matches = [
        child for child in search_root.rglob("*")
        if child.is_file()
        and child.suffix.lower() in suffixes
        and not child.name.startswith("._")
    ]
    return sorted(matches)


def discover_archives(path: Path) -> list[Path]:
    """Resolve archive input from a direct file or a Ren'Py folder."""
    return discover_matching_files(path, ARCHIVE_SUFFIXES)


def discover_script_files(paths: list[Path]) -> list[Path]:
    """Resolve compiled script inputs from files, game folders, or project roots."""
    discovered: list[Path] = []
    seen: set[Path] = set()

    for path in paths:
        try:
            matches = discover_matching_files(path, SCRIPT_SUFFIXES)
        except ValueError:
            if path.is_file():
                err_console.print(f"[yellow]Warning:[/] {path} is not an RPYC file, skipping")
                continue
            raise

        for match in matches:
            if match not in seen:
                seen.add(match)
                discovered.append(match)

    return discovered


@app.callback()
def main(
    version: Annotated[
        bool | None,
        typer.Option(
            "--version",
            "-V",
            help="Show version information.",
            callback=version_callback,
            is_eager=True,
        ),
    ] = None,
) -> None:
    """A modern tool for working with Ren'Py archive files."""


@app.command("list")
def list_files(
    archive: Annotated[
        Path,
        typer.Argument(help="The Ren'Py archive file to list."),
    ],
    tree: Annotated[
        bool,
        typer.Option("--tree", "-t", help="Display files as a tree structure."),
    ] = False,
) -> None:
    """List files in a Ren'Py archive.

    Example:
        rpa-toolkit list game.rpa
        rpa-toolkit list --tree game.rpa
    """
    try:
        archives = discover_archives(archive)
        if not archives:
            err_console.print(f"[red]Error:[/] No archive files found in: {archive}")
            raise typer.Exit(1)

        for idx, archive_path in enumerate(archives):
            with RenPyArchive(archive_path) as rpa:
                files = sorted(rpa.list())

                if not files:
                    rprint(f"[yellow]Archive is empty:[/] {archive_path}")
                    continue

                if tree:
                    root = Tree(
                        f"[bold cyan]{archive_path.name}[/] [dim]({len(files)} files)[/]",
                        guide_style="dim",
                    )
                    tree_nodes: dict[str, Tree] = {}

                    for filepath in files:
                        parts = filepath.split("/")
                        current_path = ""
                        current_node = root

                        for i, part in enumerate(parts):
                            current_path = f"{current_path}/{part}" if current_path else part
                            is_file = i == len(parts) - 1

                            if current_path not in tree_nodes:
                                if is_file:
                                    node = current_node.add(f"[green]{part}[/]")
                                else:
                                    node = current_node.add(f"[blue]{part}/[/]")
                                tree_nodes[current_path] = node

                            current_node = tree_nodes[current_path]

                    console.print(root)
                else:
                    table = Table(
                        title=f"[bold]Contents of {archive_path.name}[/]",
                        show_header=True,
                        header_style="bold cyan",
                    )
                    table.add_column("#", style="dim", width=6)
                    table.add_column("File Path", style="green")

                    for file_idx, filepath in enumerate(files, 1):
                        table.add_row(str(file_idx), filepath)

                    console.print(table)
                    rprint(f"\n[dim]Total: {len(files)} files[/]")

            if idx < len(archives) - 1:
                rprint("")

    except FileNotFoundError:
        err_console.print(f"[red]Error:[/] Archive file not found: {archive}")
        raise typer.Exit(1) from None
    except ValueError as e:
        err_console.print(f"[red]Error:[/] {e}")
        raise typer.Exit(1) from None


@app.command("extract")
def extract_files(
    archive: Annotated[
        Path,
        typer.Argument(help="The Ren'Py archive file to extract from."),
    ],
    files: Annotated[
        list[str] | None,
        typer.Argument(help="Specific files to extract (all if not specified)."),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output directory (default: <archive_dir>/<archive_name>/)."),
    ] = None,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Show detailed extraction progress."),
    ] = False,
) -> None:
    """Extract files from a Ren'Py archive.

    Example:
        rpa-toolkit extract game.rpa
        rpa-toolkit extract -o output/ game.rpa
        rpa-toolkit extract game.rpa script.rpyc images/logo.png
    """
    try:
        archives = discover_archives(archive)
        if not archives:
            err_console.print(f"[red]Error:[/] No archive files found in: {archive}")
            raise typer.Exit(1)

        total_extracted = 0

        for archive_path in archives:
            archive_output = output
            if archive_output is None:
                archive_output = archive_path.parent / archive_path.stem
            elif len(archives) > 1:
                archive_output = output / archive_path.stem

            with RenPyArchive(archive_path, verbose=verbose) as rpa:
                if files:
                    to_extract = list(files)
                else:
                    to_extract = rpa.list()

                if not to_extract:
                    rprint(f"[yellow]No files to extract from {archive_path.name}.[/]")
                    continue

                archive_output.mkdir(parents=True, exist_ok=True)

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[bold blue]{task.description}"),
                    BarColumn(bar_width=40),
                    MofNCompleteColumn(),
                    TextColumn("[cyan]{task.fields[current_file]}"),
                    TimeElapsedColumn(),
                    TimeRemainingColumn(),
                    console=console,
                    transient=True,
                ) as progress:
                    task = progress.add_task(
                        f"Extracting {archive_path.name}",
                        total=len(to_extract),
                        current_file="",
                    )

                    extracted = 0
                    for file_arg in to_extract:
                        archive_member, out_path = parse_file_mapping(file_arg)
                        display_name = (
                            archive_member if len(archive_member) <= 40
                            else f"...{archive_member[-37:]}"
                        )
                        progress.update(task, current_file=display_name)

                        try:
                            contents = rpa.read(archive_member)
                            full_path = archive_output / out_path
                            full_path.parent.mkdir(parents=True, exist_ok=True)
                            full_path.write_bytes(contents)
                            extracted += 1

                            if verbose:
                                progress.console.print(
                                    f"  [green]\u2713[/] {archive_member} -> {full_path}"
                                )

                        except FileNotFoundError:
                            progress.console.print(
                                f"  [red]\u2717[/] {archive_member} [dim](not found)[/]"
                            )

                        progress.advance(task)

                total_extracted += extracted
                rprint(
                    f"\n[green]Successfully extracted {extracted} files from "
                    f"{archive_path.name} to {archive_output}[/]"
                )

        if total_extracted == 0:
            raise typer.Exit(1)

    except FileNotFoundError:
        err_console.print(f"[red]Error:[/] Archive file not found: {archive}")
        raise typer.Exit(1) from None
    except ValueError as e:
        err_console.print(f"[red]Error:[/] {e}")
        raise typer.Exit(1) from None


@app.command("create")
def create_archive(
    archive: Annotated[
        Path,
        typer.Argument(help="The Ren'Py archive file to create."),
    ],
    files: Annotated[
        list[str],
        typer.Argument(help="Files or directories to add to the archive."),
    ],
    two: Annotated[
        bool,
        typer.Option("--two", "-2", help="Use RPAv2 format."),
    ] = False,
    three: Annotated[
        bool,
        typer.Option("--three", "-3", help="Use RPAv3 format (default)."),
    ] = True,
    key: Annotated[
        str | None,
        typer.Option("--key", "-k", help="Obfuscation key in hex (default: 0xDEADBEEF)."),
    ] = None,
    padding: Annotated[
        int,
        typer.Option("--padding", "-p", help="Maximum padding bytes between files."),
    ] = 0,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Show detailed creation progress."),
    ] = False,
) -> None:
    """Create a new Ren'Py archive from files.

    Example:
        rpa-toolkit create game.rpa images/ scripts/
        rpa-toolkit create -2 --key 12345 game.rpa data/
    """
    version = get_rpa_version(two)
    obfuscation_key = int(key, 16) if key else 0xDEADBEEF

    try:
        rpa = RenPyArchive(
            version=version,
            padlength=padding,
            key=obfuscation_key,
            verbose=verbose,
        )

        # Collect all files to add
        files_to_add: list[tuple[str, Path]] = []

        def collect_files(file_arg: str) -> None:
            archive_path, real_path = parse_file_mapping(file_arg)
            path = Path(real_path)

            if path.is_dir():
                for child in path.rglob("*"):
                    if child.is_file():
                        rel = child.relative_to(path)
                        files_to_add.append((f"{archive_path}/{rel}", child))
            elif path.is_file():
                files_to_add.append((archive_path, path))
            else:
                err_console.print(f"[yellow]Warning:[/] {real_path} not found, skipping")

        for f in files:
            collect_files(f)

        if not files_to_add:
            err_console.print("[red]Error:[/] No files to add to archive")
            raise typer.Exit(1)

        # Add files with progress
        with Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            BarColumn(bar_width=40),
            MofNCompleteColumn(),
            TextColumn("[cyan]{task.fields[current_file]}"),
            TimeElapsedColumn(),
            TimeRemainingColumn(),
            console=console,
            transient=True,
        ) as progress:
            task = progress.add_task("Adding files", total=len(files_to_add), current_file="")

            for archive_path, real_path in files_to_add:
                # Update progress with current file
                display_name = (
                    archive_path if len(archive_path) <= 40
                    else f"...{archive_path[-37:]}"
                )
                progress.update(task, current_file=display_name)
                try:
                    content = real_path.read_bytes()
                    rpa.add(archive_path, content)

                    if verbose:
                        progress.console.print(f"  [green]+[/] {archive_path}")

                except Exception as e:
                    progress.console.print(f"  [red]\u2717[/] {archive_path}: {e}")

                progress.advance(task)

        # Save archive
        rprint(f"\n[cyan]Saving archive as RPAv{version}...[/]")
        rpa.save(archive)

        rprint(
            f"[green]Successfully created {archive} ({len(files_to_add)} files, RPAv{version})[/]"
        )

    except Exception as e:
        err_console.print(f"[red]Error:[/] Could not create archive: {e}")
        raise typer.Exit(1) from None


@app.command("append")
def append_files(
    archive: Annotated[
        Path,
        typer.Argument(help="The Ren'Py archive to append to."),
    ],
    files: Annotated[
        list[str],
        typer.Argument(help="Files or directories to append."),
    ],
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Alternative output archive file."),
    ] = None,
    two: Annotated[
        bool,
        typer.Option("--two", "-2", help="Save as RPAv2 format."),
    ] = False,
    three: Annotated[
        bool,
        typer.Option("--three", "-3", help="Save as RPAv3 format (default)."),
    ] = True,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Show detailed progress."),
    ] = False,
) -> None:
    """Append files to an existing Ren'Py archive.

    Example:
        rpa-toolkit append game.rpa new_images/
        rpa-toolkit append -o game_new.rpa game.rpa extra.rpyc
    """
    try:
        version = get_rpa_version(two)
        out_path = output or archive

        with RenPyArchive(archive, verbose=verbose) as rpa:
            # Collect files to add
            files_to_add: list[tuple[str, Path]] = []

            def collect_files(file_arg: str) -> None:
                archive_path, real_path = parse_file_mapping(file_arg)
                path = Path(real_path)

                if path.is_dir():
                    for child in path.rglob("*"):
                        if child.is_file():
                            rel = child.relative_to(path)
                            files_to_add.append((f"{archive_path}/{rel}", child))
                elif path.is_file():
                    files_to_add.append((archive_path, path))

            for f in files:
                collect_files(f)

            # Add files with progress
            added = 0
            with Progress(
                SpinnerColumn(),
                TextColumn("[bold blue]{task.description}"),
                BarColumn(bar_width=40),
                MofNCompleteColumn(),
                TextColumn("[cyan]{task.fields[current_file]}"),
                TimeElapsedColumn(),
                TimeRemainingColumn(),
                console=console,
                transient=True,
            ) as progress:
                task = progress.add_task("Appending", total=len(files_to_add), current_file="")

                for archive_path, real_path in files_to_add:
                    # Update progress with current file
                    display_name = (
                        archive_path if len(archive_path) <= 40
                        else f"...{archive_path[-37:]}"
                    )
                    progress.update(task, current_file=display_name)
                    try:
                        content = real_path.read_bytes()
                        rpa.add(archive_path, content)
                        added += 1

                        if verbose:
                            progress.console.print(f"  [green]+[/] {archive_path}")

                    except ValueError as e:
                        progress.console.print(f"  [yellow]![/] {archive_path}: {e}")

                    progress.advance(task)

            # Save
            rpa.version = version
            rpa.save(out_path)

            rprint(f"[green]Successfully appended {added} files to {out_path}[/]")

    except FileNotFoundError:
        err_console.print(f"[red]Error:[/] Archive not found: {archive}")
        raise typer.Exit(1) from None
    except Exception as e:
        err_console.print(f"[red]Error:[/] {e}")
        raise typer.Exit(1) from None


@app.command("delete")
def delete_files(
    archive: Annotated[
        Path,
        typer.Argument(help="The Ren'Py archive to delete from."),
    ],
    files: Annotated[
        list[str],
        typer.Argument(help="Files to delete from the archive."),
    ],
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Alternative output archive file."),
    ] = None,
    two: Annotated[
        bool,
        typer.Option("--two", "-2", help="Save as RPAv2 format."),
    ] = False,
    three: Annotated[
        bool,
        typer.Option("--three", "-3", help="Save as RPAv3 format (default)."),
    ] = True,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Show detailed progress."),
    ] = False,
) -> None:
    """Delete files from a Ren'Py archive.

    Example:
        rpa-toolkit delete game.rpa unused.rpyc old_image.png
        rpa-toolkit delete -o game_clean.rpa game.rpa temp/
    """
    try:
        version = get_rpa_version(two)
        out_path = output or archive

        with RenPyArchive(archive, verbose=verbose) as rpa:
            deleted = 0
            not_found = 0

            with Progress(
                SpinnerColumn(),
                TextColumn("[bold blue]{task.description}"),
                BarColumn(bar_width=40),
                MofNCompleteColumn(),
                TextColumn("[cyan]{task.fields[current_file]}"),
                TimeElapsedColumn(),
                console=console,
                transient=True,
            ) as progress:
                task = progress.add_task("Deleting", total=len(files), current_file="")

                for filepath in files:
                    # Update progress with current file
                    display_name = (
                        filepath if len(filepath) <= 40
                        else f"...{filepath[-37:]}"
                    )
                    progress.update(task, current_file=display_name)

                    try:
                        rpa.remove(filepath)
                        deleted += 1
                        if verbose:
                            progress.console.print(f"  [red]-[/] {filepath}")
                    except FileNotFoundError:
                        not_found += 1
                        progress.console.print(
                            f"  [yellow]![/] {filepath} [dim](not found)[/]"
                        )

                    progress.advance(task)

            if deleted == 0:
                rprint("[yellow]No files were deleted.[/]")
                return

            rpa.version = version
            rpa.save(out_path)

            rprint(f"[green]Successfully deleted {deleted} files from {out_path}[/]")

    except FileNotFoundError:
        err_console.print(f"[red]Error:[/] Archive not found: {archive}")
        raise typer.Exit(1) from None
    except Exception as e:
        err_console.print(f"[red]Error:[/] {e}")
        raise typer.Exit(1) from None


@app.command("info")
def show_info(
    archive: Annotated[
        Path,
        typer.Argument(help="The Ren'Py archive to inspect."),
    ],
) -> None:
    """Show detailed information about a Ren'Py archive.

    Example:
        rpa-toolkit info game.rpa
    """
    try:
        archives = discover_archives(archive)
        if not archives:
            err_console.print(f"[red]Error:[/] No archive files found in: {archive}")
            raise typer.Exit(1)

        for idx, archive_path in enumerate(archives):
            with RenPyArchive(archive_path) as rpa:
                files = rpa.list()
                file_size = archive_path.stat().st_size

                info_table = Table(show_header=False, box=None, padding=(0, 2))
                info_table.add_column("Property", style="cyan")
                info_table.add_column("Value")

                info_table.add_row("Archive", str(archive_path.absolute()))
                info_table.add_row("Version", f"RPA v{rpa.version}")
                info_table.add_row("File Count", str(len(files)))
                info_table.add_row(
                    "Archive Size",
                    f"{file_size:,} bytes ({file_size / 1024:.1f} KB)",
                )

                if rpa.version in (RPAVersion.RPA3, RPAVersion.RPA3_2):
                    info_table.add_row("Obfuscation Key", f"0x{rpa.key:08X}")

                console.print(
                    Panel(
                        info_table,
                        title=f"[bold]Archive Information: {archive_path.name}[/]",
                        border_style="cyan",
                    )
                )

                extensions: dict[str, int] = {}
                for file_path in files:
                    ext = Path(file_path).suffix.lower() or "(no extension)"
                    extensions[ext] = extensions.get(ext, 0) + 1

                if extensions:
                    ext_table = Table(title="File Types", show_header=True, header_style="bold")
                    ext_table.add_column("Extension")
                    ext_table.add_column("Count", justify="right")

                    for ext, count in sorted(extensions.items(), key=lambda x: -x[1]):
                        ext_table.add_row(ext, str(count))

                    console.print(ext_table)

            if idx < len(archives) - 1:
                rprint("")

    except FileNotFoundError:
        err_console.print(f"[red]Error:[/] Archive not found: {archive}")
        raise typer.Exit(1) from None
    except ValueError as e:
        err_console.print(f"[red]Error:[/] {e}")
        raise typer.Exit(1) from None


@app.command("decompile")
def decompile_files(
    files: Annotated[
        list[Path],
        typer.Argument(help="RPYC files or directories to decompile."),
    ],
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output directory for decompiled files."),
    ] = None,
    clobber: Annotated[
        bool,
        typer.Option("--clobber", "-c", help="Overwrite existing output files."),
    ] = False,
    dump: Annotated[
        bool,
        typer.Option("--dump", "-d", help="Dump AST instead of decompiling."),
    ] = False,
    no_init_offset: Annotated[
        bool,
        typer.Option("--no-init-offset", help="Disable init offset detection."),
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Show detailed progress."),
    ] = False,
) -> None:
    """Decompile .rpyc/.rpymc files to .rpy/.rpym source.

    Example:
        rpa-toolkit decompile script.rpyc
        rpa-toolkit decompile -o output/ game/
        rpa-toolkit decompile --dump script.rpyc
    """
    from rpatool.rpyc import decompile_rpyc_file, get_output_extension, is_rpyc_file

    try:
        rpyc_files = [
            path for path in discover_script_files(files)
            if is_rpyc_file(path)
        ]
    except FileNotFoundError as exc:
        err_console.print(f"[red]Error:[/] File not found: {exc.filename}")
        raise typer.Exit(1) from None

    if not rpyc_files:
        err_console.print("[red]Error:[/] No RPYC files found to decompile")
        raise typer.Exit(1)

    rprint(f"[cyan]Found {len(rpyc_files)} file(s) to decompile[/]")

    # Decompile with progress
    success_count = 0
    error_count = 0
    skip_count = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold blue]{task.description}"),
        BarColumn(bar_width=40),
        MofNCompleteColumn(),
        TextColumn("[cyan]{task.fields[current_file]}"),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("Decompiling", total=len(rpyc_files), current_file="")

        for rpyc_path in rpyc_files:
            # Update progress with current file
            display_name = (
                rpyc_path.name if len(rpyc_path.name) <= 40
                else f"...{rpyc_path.name[-37:]}"
            )
            progress.update(task, current_file=display_name)
            # Determine output path
            if output:
                # Preserve relative structure in output directory
                try:
                    rel_path = rpyc_path.relative_to(rpyc_path.parent)
                except ValueError:
                    rel_path = rpyc_path.name

                ext = ".txt" if dump else get_output_extension(rpyc_path)
                out_path = output / Path(rel_path).with_suffix(ext)
                out_path.parent.mkdir(parents=True, exist_ok=True)
            else:
                out_path = None  # Use default (same directory)

            result = decompile_rpyc_file(
                rpyc_path,
                output_path=out_path,
                overwrite=clobber,
                dump=dump,
                init_offset=not no_init_offset,
            )

            if result.success:
                success_count += 1
                if verbose:
                    actual_out = out_path or rpyc_path.with_suffix(
                        ".txt" if dump else get_output_extension(rpyc_path)
                    )
                    progress.console.print(
                        f"  [green]\u2713[/] {rpyc_path.name} -> {actual_out.name}"
                    )

                for warning in result.warnings:
                    progress.console.print(f"    [yellow]Warning:[/] {warning}")
            elif "already exists" in (result.error or ""):
                skip_count += 1
                if verbose:
                    progress.console.print(
                        f"  [yellow]\u2192[/] {rpyc_path.name} [dim](skipped)[/]"
                    )
            else:
                error_count += 1
                progress.console.print(f"  [red]\u2717[/] {rpyc_path.name}: {result.error}")

            progress.advance(task)

    # Summary
    rprint("")
    if success_count > 0:
        rprint(f"[green]\u2713 Successfully decompiled {success_count} file(s)[/]")
    if skip_count > 0:
        rprint(f"[yellow]\u2192 Skipped {skip_count} file(s) (use --clobber to overwrite)[/]")
    if error_count > 0:
        rprint(f"[red]\u2717 Failed to decompile {error_count} file(s)[/]")
        raise typer.Exit(1)


@app.command("extract-decompile")
def extract_and_decompile(
    archive: Annotated[
        Path,
        typer.Argument(help="The Ren'Py archive file to extract and decompile."),
    ],
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Output directory (default: <archive_dir>/<archive_name>/)."),
    ] = None,
    clobber: Annotated[
        bool,
        typer.Option("--clobber", "-c", help="Overwrite existing output files."),
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Show detailed progress."),
    ] = False,
) -> None:
    """Extract an archive and decompile all RPYC files in one step.

    Example:
        rpa-toolkit extract-decompile game.rpa
        rpa-toolkit extract-decompile -o output/ game.rpa
    """
    from rpatool.rpyc import decompile_rpyc, get_output_extension, is_rpyc_file

    try:
        archives = discover_archives(archive)
        if not archives:
            err_console.print(f"[red]Error:[/] No archive files found in: {archive}")
            raise typer.Exit(1)

        total_extracted = 0
        total_decompiled = 0
        total_errors = 0

        for archive_path in archives:
            archive_output = output
            if archive_output is None:
                archive_output = archive_path.parent / archive_path.stem
            elif len(archives) > 1:
                archive_output = output / archive_path.stem

            with RenPyArchive(archive_path, verbose=verbose) as rpa:
                files = rpa.list()

                if not files:
                    rprint(f"[yellow]Archive is empty:[/] {archive_path}")
                    continue

                archive_output.mkdir(parents=True, exist_ok=True)

                extracted = 0
                decompiled = 0
                errors = 0

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[bold blue]{task.description}"),
                    BarColumn(bar_width=40),
                    MofNCompleteColumn(),
                    TextColumn("[cyan]{task.fields[current_file]}"),
                    TimeElapsedColumn(),
                    TimeRemainingColumn(),
                    console=console,
                    transient=True,
                ) as progress:
                    task = progress.add_task(
                        f"Processing {archive_path.name}",
                        total=len(files),
                        current_file="",
                    )

                    for filepath in files:
                        display_name = (
                            filepath if len(filepath) <= 40
                            else f"...{filepath[-37:]}"
                        )
                        progress.update(task, current_file=display_name)
                        try:
                            contents = rpa.read(filepath)
                            out_path = archive_output / filepath
                            out_path.parent.mkdir(parents=True, exist_ok=True)

                            file_path_obj = Path(filepath)
                            if is_rpyc_file(file_path_obj):
                                result = decompile_rpyc(contents)

                                if result.success:
                                    ext = get_output_extension(file_path_obj)
                                    decompiled_path = out_path.with_suffix(ext)

                                    if not clobber and decompiled_path.exists():
                                        if verbose:
                                            progress.console.print(
                                                f"  [yellow]\u2192[/] {filepath} [dim](skipped)[/]"
                                            )
                                    else:
                                        decompiled_path.write_text(result.source, encoding="utf-8")
                                        decompiled += 1

                                        if verbose:
                                            msg = f"  [green]\u2713[/] {filepath} -> "
                                            msg += str(decompiled_path.name)
                                            progress.console.print(msg)
                                else:
                                    out_path.write_bytes(contents)
                                    extracted += 1

                                    if verbose:
                                        progress.console.print(
                                            f"  [yellow]![/] {filepath} (extracted, decompile failed)"
                                        )
                            elif not clobber and out_path.exists():
                                if verbose:
                                    progress.console.print(
                                        f"  [yellow]\u2192[/] {filepath} [dim](skipped)[/]"
                                    )
                            else:
                                out_path.write_bytes(contents)
                                extracted += 1

                                if verbose:
                                    progress.console.print(f"  [green]\u2713[/] {filepath}")

                        except Exception as e:
                            errors += 1
                            progress.console.print(f"  [red]\u2717[/] {filepath}: {e}")

                        progress.advance(task)

                total_extracted += extracted
                total_decompiled += decompiled
                total_errors += errors

                rprint("")
                rprint(
                    f"[green]Extracted {extracted} files, decompiled {decompiled} scripts "
                    f"from {archive_path.name} to {archive_output}[/]"
                )
                if errors > 0:
                    rprint(f"[red]Errors: {errors}[/]")

        if total_errors > 0:
            raise typer.Exit(1)

    except FileNotFoundError:
        err_console.print(f"[red]Error:[/] Archive file not found: {archive}")
        raise typer.Exit(1) from None
    except ValueError as e:
        err_console.print(f"[red]Error:[/] {e}")
        raise typer.Exit(1) from None


def cli() -> None:
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    cli()
