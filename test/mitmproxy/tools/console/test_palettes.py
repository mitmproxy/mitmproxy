import urwid

import mitmproxy_rs
from mitmproxy.tools.console import palettes


class TestPalette:
    def test_helptext(self):
        for i in palettes.palettes.values():
            assert i.palette(False)
        for i in palettes.palettes.values():
            assert i.palette(True)

    def test_has_tags(self):
        missing = set(mitmproxy_rs.syntax_highlight.tags()) - set(
            palettes.Palette._fields
        )
        assert not missing, f"Missing styles for tags: {missing}"

    def test_empty_tag_styled_like_text(self):
        for name, pal in palettes.palettes.items():
            for transparent in (False, True):
                entries = {entry[0]: entry[1:] for entry in pal.palette(transparent)}
                assert "" in entries, (
                    f"{name} (transparent={transparent}) missing '' entry"
                )
                assert entries[""] == entries["text"], (
                    f"{name} (transparent={transparent}) '' entry differs from 'text'"
                )

    def test_opaque_palette_has_no_default_background(self):
        for name, pal in palettes.palettes.items():
            screen = urwid.raw_display.Screen()
            screen.set_terminal_properties(256)
            screen.register_palette(pal.palette(transparent=False))

            expected_low_bg = pal.low["background"][1]
            expected_high_bg = (
                pal.high["background"][1]
                if pal.high and "background" in pal.high
                else expected_low_bg
            )

            for attr, (basic, _mono, _h88, h256, _htrue) in screen._palette.items():
                if attr is None:
                    continue
                assert basic.background != "default", (
                    f"{name}: low-color background for {attr!r} is 'default'"
                )
                assert h256.background != "default", (
                    f"{name}: high-color background for {attr!r} is 'default'"
                )

            assert (
                screen._palette[""][0].background
                == urwid.AttrSpec("default", expected_low_bg, 16).background
            )
            assert (
                screen._palette[""][3].background
                == urwid.AttrSpec("default", expected_high_bg, 256).background
            )
            assert "" in screen._pal_escape

    def test_transparent_palette_uses_default_background(self):
        for name, pal in palettes.palettes.items():
            screen = urwid.raw_display.Screen()
            screen.set_terminal_properties(256)
            screen.register_palette(pal.palette(transparent=True))

            assert screen._palette["background"][0].background == "default"
            assert screen._palette["background"][3].background == "default"
            assert screen._palette[""][0].background == "default"
            assert screen._palette[""][3].background == "default"
            assert screen._pal_attrspec[""] == screen._pal_attrspec["text"]

    def test_syntax_highlight_renders_with_opaque_background(self):
        chunks = mitmproxy_rs.syntax_highlight.highlight('{"a": 1}\n', language="yaml")
        widget = urwid.AttrMap(urwid.Text(chunks), "background")
        canvas = widget.render((20,))

        for name, pal in palettes.palettes.items():
            screen = urwid.raw_display.Screen()
            screen.set_terminal_properties(256)
            screen.register_palette(pal.palette(transparent=False))

            for row in canvas.content():
                for attr, _cs, _text in row:
                    assert attr in screen._pal_attrspec, (
                        f"{name}: unregistered attribute {attr!r}"
                    )
                    assert screen._pal_attrspec[attr].background != "default", (
                        f"{name}: transparent background for {attr!r}"
                    )
