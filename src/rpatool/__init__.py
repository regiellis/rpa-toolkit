"""Public package exports for rpa-toolkit.

This package entrypoint re-exports the core archive API and decompilation
helpers so library users can import commonly used functionality directly from
`rpatool`.
"""

from rpatool.archive import RenPyArchive
from rpatool.rpyc import (
    BadRpycError,
    DecompileResult,
    decompile_rpyc,
    decompile_rpyc_file,
    is_rpyc_file,
)

__version__ = "3.0.0"
__all__ = [
    "RenPyArchive",
    "BadRpycError",
    "DecompileResult",
    "decompile_rpyc",
    "decompile_rpyc_file",
    "is_rpyc_file",
    "__version__",
]
