import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def system_library_path() -> Iterator[None]:
    """
    Undo PyInstaller's changes to `LD_LIBRARY_PATH` while starting external programs.

    On Linux, our standalone binaries run with `LD_LIBRARY_PATH` pointing to the bundled
    libraries. System programs that inherit it may load these and fail to start.
    See https://pyinstaller.org/en/stable/runtime-information.html#ld-library-path-libpath-considerations
    """
    bundled = os.environ.get("LD_LIBRARY_PATH")
    if bundled is None or sys.platform != "linux" or not getattr(sys, "frozen", False):
        yield
        return

    original = os.environ.get("LD_LIBRARY_PATH_ORIG")
    if original is None:
        del os.environ["LD_LIBRARY_PATH"]
    else:
        os.environ["LD_LIBRARY_PATH"] = original
    try:
        yield
    finally:
        os.environ["LD_LIBRARY_PATH"] = bundled
