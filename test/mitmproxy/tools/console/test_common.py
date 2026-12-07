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


def test_format_keyvals_long_header():
    header = "X-Account-Storage-Policy-Policy-0-Bytes-Used"

    widget = common.format_keyvals([(header, "1234")])[0]

    canvas = widget.render((100,))

    assert header.encode() in canvas.text[0]
    assert b"1234" in canvas.text[0]


def test_format_keyvals_resize():
    header = "X-Account-Storage-Policy-Policy-0-Bytes-Used"
    widget = common.format_keyvals([(header, "1234")])[0]

    assert header.encode() in widget.render((100,)).text[0]

    narrow = widget.render((40,))
    assert narrow.rows() > 1
    assert b"1234" in narrow.text[0]

    assert header.encode() in widget.render((100,)).text[0]


def test_format_keyvals_split_layout():
    header = "X-Account-Storage-Policy-Policy-0-Bytes-Used"
    widget = common.format_keyvals([(header, "1234")])[0]

    layout = urwid.Columns(
        [
            (60, urwid.Text("Sidebar")),
            widget,
        ]
    )

    narrow = layout.render((100,))
    assert narrow.rows() > 1
    assert b"1234" in narrow.text[0]

    wide = layout.render((160,))
    assert header.encode() in wide.text[0]


def test_format_keyvals_column_alignment():
    header = "X-Account-Storage-Policy-Policy-0-Bytes-Used"

    widgets = common.format_keyvals(
        [
            (header, "1234"),
            ("Content-Type", "5678"),
        ]
    )

    first = widgets[0].render((100,)).text[0]
    second = widgets[1].render((100,)).text[0]

    assert first.index(b"1234") == second.index(b"5678")
