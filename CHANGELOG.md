# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [3.0.0] - 2026-03-07

### Added
- Auto-discovery for archive commands when given a Ren'Py project root or `game/` folder.
- Auto-discovery for decompile inputs when given a Ren'Py project root or `game/` folder.

## [2.0.0] - 2026-03-01

### Added
- Modernized CLI built with `typer` and `rich`.
- Full read/write support for Ren'Py RPA v2 and v3 formats.
- Read support for legacy RPA v1 and v3.2 formats.
- RPYC/RPYMC decompilation commands and Python API helpers.
- Test suite, linting, typing, and packaging improvements.

[Unreleased]: https://github.com/rellis/rpa-toolkit/compare/v3.0.0...HEAD
[3.0.0]: https://github.com/rellis/rpa-toolkit/releases/tag/v3.0.0
[2.0.0]: https://github.com/rellis/rpa-toolkit/releases/tag/v2.0.0
