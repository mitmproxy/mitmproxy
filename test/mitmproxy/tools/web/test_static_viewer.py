import json
from unittest import mock

from mitmproxy import flowfilter
from mitmproxy.addons import readfile
from mitmproxy.addons import save
from mitmproxy.test import taddons
from mitmproxy.test import tflow
from mitmproxy.tools.web import static_viewer
from mitmproxy.tools.web.app import flow_to_json


def test_save_static(tmpdir):
    tmpdir.mkdir("static")
    static_viewer.save_static(tmpdir)
    assert len(tmpdir.listdir()) == 2
    assert tmpdir.join("index.html").check(file=1)
    assert tmpdir.join("static/static.js").read() == "MITMWEB_STATIC = true;"


def test_save_filter_help(tmpdir):
    static_viewer.save_filter_help(tmpdir)
    f = tmpdir.join("/filter-help.json")
    assert f.check(file=1)
    assert f.read() == json.dumps(dict(commands=flowfilter.help))


def test_save_settings(tmpdir):
    static_viewer.save_settings(tmpdir)
    f = tmpdir.join("/settings.json")
    assert f.check(file=1)


def test_save_flows(tmpdir):
    flows = [tflow.tflow(resp=False), tflow.tflow(resp=True)]
    static_viewer.save_flows(tmpdir, flows)
    assert tmpdir.join("flows.json").check(file=1)
    assert tmpdir.join("flows.json").read() == json.dumps(
        [flow_to_json(f) for f in flows]
    )


def test_save_flows_content(tmpdir):
    with taddons.context():
        flows = [tflow.tflow(resp=False), tflow.tflow(resp=True)]
        with mock.patch("time.time", mock.Mock(side_effect=[1, 2, 2] * 4)):
            static_viewer.save_flows_content(tmpdir, flows)
        flows_path = tmpdir.join("flows")
        assert len(flows_path.listdir()) == len(flows)
        for p in flows_path.listdir():
            assert p.join("request").check(dir=1)
            assert p.join("response").check(dir=1)
            assert p.join("request/content.data").check(file=1)
            assert p.join("request/content").check(dir=1)
            assert p.join("response/content.data").check(file=1)
            assert p.join("response/content").check(dir=1)
            assert p.join("request/content/Auto.json").check(file=1)
            assert p.join("response/content/Auto.json").check(file=1)


def test_save_flows_content_missing_body(tmp_path):
    f = tflow.tflow(resp=True)
    f.request.raw_content = None
    f.response.raw_content = None
    with taddons.context():
        static_viewer.save_flows_content(tmp_path, [f])
    for part in ("request", "response"):
        path = tmp_path / "flows" / f.id / part
        assert (path / "content.data").read_bytes() == b""
        view = json.loads((path / "content" / "Auto.json").read_text())
        assert view["text"] == "Content is missing."


def test_save_flows_content_invalid_encoding(tmp_path):
    f = tflow.tflow(resp=True)
    f.response.headers["content-encoding"] = "gzip"
    f.response.raw_content = b"not gzip"
    with taddons.context():
        static_viewer.save_flows_content(tmp_path, [f])
    data = tmp_path / "flows" / f.id / "response" / "content.data"
    assert data.read_bytes() == b"not gzip"


def test_export_non_http_flows(tmp_path):
    http_flow = tflow.tflow(resp=True)
    flows = [
        tflow.ttcpflow(),
        tflow.tudpflow(),
        tflow.tdnsflow(resp=True),
        http_flow,
    ]
    with taddons.context():
        static_viewer.StaticViewer().export(tmp_path, flows)
    exported = json.loads((tmp_path / "flows.json").read_text())
    assert [f["type"] for f in exported] == ["tcp", "udp", "dns", "http"]
    assert [p.name for p in (tmp_path / "flows").iterdir()] == [http_flow.id]


async def test_static_viewer(tmpdir):
    s = static_viewer.StaticViewer()
    rf = readfile.ReadFile()
    sa = save.Save()
    with taddons.context(rf) as tctx:
        sa.save([tflow.tflow(resp=True)], str(tmpdir.join("foo")))
        tctx.master.addons.add(s)
        tctx.configure(s, web_static_viewer=str(tmpdir), rfile=str(tmpdir.join("foo")))
        assert tmpdir.join("index.html").check(file=1)
        assert tmpdir.join("static").check(dir=1)
        assert tmpdir.join("flows").check(dir=1)
