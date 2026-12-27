import os
import sys
from unittest import mock

import pytest

from mitmproxy.exceptions import OptionsError
from mitmproxy.test import taddons
from mitmproxy.tools.web import webaddons


class TestWebAuth:
    def test_token_auth(self):
        a = webaddons.WebAuth()
        with taddons.context(webaddons.WebAddon(), a) as tctx:
            assert not a.is_valid_password("")
            assert not a.is_valid_password("invalid")
            assert not a.is_valid_password("test")

            tctx.options.web_password = ""
            assert not a.is_valid_password("")
            assert not a.is_valid_password("invalid")
            assert not a.is_valid_password("test")
            assert a.is_valid_password(a._password)
            assert "token" in a.web_url

    def test_plaintext_auth(self, caplog):
        a = webaddons.WebAuth()
        with taddons.context(webaddons.WebAddon(), a) as tctx:
            tctx.options.web_password = "test"
            assert "Consider using an argon2 hash" in caplog.text
            assert not a.is_valid_password("")
            assert not a.is_valid_password("invalid")
            assert a.is_valid_password("test")
            assert "token" not in a.web_url

    def test_argon2_auth(self, caplog):
        a = webaddons.WebAuth()
        with taddons.context(webaddons.WebAddon(), a) as tctx:
            tctx.options.web_password = (
                "$argon2id$v=19$m=8,t=1,p=1$c2FsdHNhbHQ$ieVgG5ysTJFx4k/KvmC9aQ"
            )
            assert not a.is_valid_password("")
            assert not a.is_valid_password("invalid")
            assert a.is_valid_password("test")
            assert "token" not in a.web_url

    def test_invalid_hash(self, caplog):
        a = webaddons.WebAuth()
        with taddons.context(webaddons.WebAddon(), a) as tctx:
            with pytest.raises(OptionsError):
                tctx.options.web_password = "$argon2id$"
            assert not a.is_valid_password("")
            assert not a.is_valid_password("test")

    def test_web_theme_option(self):
        with taddons.context(webaddons.WebAddon()) as tctx:
            assert tctx.options.web_theme == "system"
            assert tctx.options._options["web_theme"].choices == [
                "system",
                "dark",
                "light",
            ]
            tctx.options.web_theme = "dark"
            assert tctx.options.web_theme == "dark"

    @pytest.mark.parametrize(
        "web_host,web_port,expected_web_url",
        [
            ("example.com", 8080, "http://example.com:8080/"),
            ("127.0.0.1", 8080, "http://127.0.0.1:8080/"),
            ("::1", 8080, "http://[::1]:8080/"),
            ("example.com", 80, "http://example.com:80/?"),
            ("127.0.0.1", 80, "http://127.0.0.1:80/?"),
            ("::1", 80, "http://[::1]:80/?"),
        ],
    )
    def test_web_url(self, caplog, web_host, web_port, expected_web_url):
        a = webaddons.WebAuth()
        with taddons.context(webaddons.WebAddon(), a) as tctx:
            tctx.options.web_host = web_host
            tctx.options.web_port = web_port
            assert a.web_url.startswith(expected_web_url), a.web_url


def test_open_browser_library_path(monkeypatch):
    """The browser must not load the libraries bundled with our binaries, see #4769."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("LD_LIBRARY_PATH", "/tmp/_MEI123")
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)
    seen = []

    def record(*_):
        seen.append(os.environ.get("LD_LIBRARY_PATH"))
        return mock.DEFAULT

    with mock.patch("webbrowser.get", side_effect=record) as get:
        get.return_value.open.side_effect = record
        get.return_value.open.return_value = True
        assert webaddons.open_browser("http://example.com/")

    # webbrowser.get may already run xdg-settings.
    assert seen == [None, None]
