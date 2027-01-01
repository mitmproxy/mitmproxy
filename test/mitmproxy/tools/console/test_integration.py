from mitmproxy.test import tflow


def test_integration(tdata, console):
    console.type(
        f":view.flows.load {tdata.path('mitmproxy/data/dumpfile-7.mitm')}<enter>"
    )
    console.type("<enter><tab><tab>")
    console.type("<space><tab><tab>")  # view second flow
    assert "http://example.com/" in console.screen_contents()


def test_options_home_end(console):
    console.type("O<home><end>")
    assert "Options" in console.screen_contents()


def test_keybindings_home_end(console):
    console.type("K<home><end>")
    assert "Key Binding" in console.screen_contents()


def test_replay_count(console):
    console.type(":replay.server.count<enter>")
    assert "Data viewer" in console.screen_contents()


def test_command_returning_empty_list(console):
    console.type(":cut @all request.host<enter>")
    assert "Data viewer" in console.screen_contents()


def test_grideditor_save_writes_edits(console, tmp_path):
    f = tflow.tflow()
    f.request.headers.clear()
    f.request.headers["keep"] = "1"
    f.request.headers["drop"] = "2"
    console.view.add([f])
    console.type("<enter>")
    console.commands.execute("console.edit.focus request-headers")

    console.type("<down>d")  # delete the "drop" row
    console.type("anew<tab>3<esc>")  # add a row and fill both cells

    path = tmp_path / "out.csv"
    console.commands.execute(f"console.grideditor.save {path}")
    assert path.read_text() == "keep,1\nnew,3\n"
