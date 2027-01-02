import pytest

from mitmproxy.test import tflow
from mitmproxy.tools.console import flowlist
from mitmproxy.tools.console import palettes


def attributes(item: flowlist.FlowItem) -> set[str | None]:
    return {
        attr for row in item.render((120,)).content() for attr, _charset, _text in row
    }


@pytest.mark.parametrize("intercepted", [False, True])
@pytest.mark.parametrize("layout", ["list", "table"])
def test_highlight_focused_flow(console, layout, intercepted):
    console.options.console_flowlist_layout = layout
    flows = tflow.tflows()
    for f in flows:
        f.intercepted = intercepted
    console.view.add(flows)
    walker = flowlist.FlowListWalker(console)

    for i, f in enumerate(flows):
        console.view.focus.flow = f
        focused, _ = walker.get_focus()
        other, _ = walker.get_next(i) if i == 0 else walker.get_prev(i)

        attrs = attributes(focused)
        assert all(a and a.startswith("focused_") for a in attrs), (f, attrs)
        for palette in palettes.palettes.values():
            assert attrs <= {entry[0] for entry in palette.palette(True)}

        assert not any(a and a.startswith("focused_") for a in attributes(other))
