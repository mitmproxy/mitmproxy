from unittest import mock

import urwid

from mitmproxy.tools.console import overlay


def chooser(choices: list[str]) -> overlay.SimpleOverlay:
    master = mock.Mock()
    # no key bindings, so navigation keys reach the list
    master.keymap.handle_only.side_effect = lambda ctx, key: key
    master.keymap.get.return_value = None
    c = overlay.Chooser(master, "Part", choices, "", lambda c: None)
    return overlay.SimpleOverlay(master, c, urwid.SolidFill("."), c.width)


def render(widget, size) -> list[str]:
    return [row.decode() for row in widget.render(size, focus=True).text]


def test_chooser_fits_small_pane():
    pane = chooser([f"choice{i}" for i in range(14)])

    rows = render(pane, (40, 10))
    assert "┌" in rows[0]
    assert "└" in rows[-1]

    # the list scrolls so that the focused choice stays visible
    for _ in range(13):
        pane.keypress((40, 10), "down")
    rows = render(pane, (40, 10))
    assert any("choice13" in row for row in rows)
    assert "└" in rows[-1]


def test_chooser_keeps_its_height_in_large_pane():
    pane = chooser(["a", "b", "c"])

    rows = [row for row in render(pane, (40, 20)) if "│" in row]
    assert len(rows) == 3
