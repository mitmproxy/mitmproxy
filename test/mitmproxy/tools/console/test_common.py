import pytest
import urwid

from mitmproxy.test import tflow
from mitmproxy.tools.console import common
from mitmproxy.tools.console.common import format_duration


def test_format_flow():
    for f in tflow.tflows():
        for render_mode in common.RenderMode:
            assert common.format_flow(f, render_mode=render_mode)
            assert common.format_flow(
                f, render_mode=render_mode, hostheader=True, focused=False
            )


@pytest.mark.parametrize("render_mode", common.RenderMode)
def test_format_flow_non_utf8(render_mode):
    """Bytes which are not UTF-8 are surrogate escapes and must still be rendered."""
    urwid.set_encoding("utf8")
    f = tflow.tflow(resp=True)
    f.request.host_header = "ex\udce9mple.com"
    f.request.path = b"/caf\xe9.p\xe9g?k\xe9=v\xe9"
    f.response.headers["content-type"] = b"text/\xe9"
    row = common.format_flow(f, render_mode=render_mode, focused=False, hostheader=True)
    text = b"\n".join(row.render((200,)).text)
    assert b"/caf?.p?g?k?=v?" in text


@pytest.mark.parametrize("align", ["left", "right"])
def test_truncated_text_non_utf8(align):
    urwid.set_encoding("utf8")
    text = "a\udce9b\udcffc"
    widget = common.truncated_plain(text, "text", align)
    assert widget.render((5,)).text == [b"a?b?c"]
    assert widget.render((3,)).text


def test_format_durations():
    assert format_duration(-0.1) == ("-100ms", "gradient_99")
    assert format_duration(0) == ("0ms", "gradient_99")
    assert format_duration(0.1) == ("100ms", "gradient_43")
    assert format_duration(100) == ("100s", "gradient_00")


def test_format_keyvals():
    assert common.format_keyvals(
        [
            ("aa", "bb"),
            ("cc", "dd"),
            ("ee", None),
        ]
    )
    wrapped = urwid.Pile(
        urwid.SimpleFocusListWalker(common.format_keyvals([("foo", "bar")]))
    )
    assert wrapped.render((30,))
    assert common.format_keyvals([("aa", wrapped)])


def test_truncated_text():
    urwid.set_encoding("utf8")
    half_width_text = common.TruncatedText("Half-width", [])
    full_width_text = common.TruncatedText("ＦＵＬＬ－ＷＩＤＴＨ", [])
    assert half_width_text.render((10,))
    assert full_width_text.render((10,))
