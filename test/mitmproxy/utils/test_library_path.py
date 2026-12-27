import os
import sys

import pytest

from mitmproxy.utils.library_path import system_library_path


@pytest.mark.parametrize(
    "frozen,platform,current,original,expected",
    [
        (True, "linux", "/tmp/_MEI123:/opt/lib", "/opt/lib", "/opt/lib"),
        (True, "linux", "/tmp/_MEI123", None, None),
        (True, "linux", None, None, None),
        (True, "darwin", "/opt/lib", None, "/opt/lib"),
        (False, "linux", "/opt/lib", None, "/opt/lib"),
    ],
)
def test_system_library_path(
    monkeypatch, frozen, platform, current, original, expected
):
    monkeypatch.setattr(sys, "frozen", frozen, raising=False)
    monkeypatch.setattr(sys, "platform", platform)
    for name, value in [
        ("LD_LIBRARY_PATH", current),
        ("LD_LIBRARY_PATH_ORIG", original),
    ]:
        monkeypatch.setenv(name, value or "")
        if value is None:
            monkeypatch.delenv(name)

    with system_library_path():
        assert os.environ.get("LD_LIBRARY_PATH") == expected
    assert os.environ.get("LD_LIBRARY_PATH") == current


def test_system_library_path_error(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("LD_LIBRARY_PATH", "/tmp/_MEI123")
    with pytest.raises(RuntimeError):
        with system_library_path():
            raise RuntimeError
    assert os.environ["LD_LIBRARY_PATH"] == "/tmp/_MEI123"
