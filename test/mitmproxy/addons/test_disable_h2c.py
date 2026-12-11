from mitmproxy import flow
from mitmproxy.addons import disable_h2c
from mitmproxy.test import taddons
from mitmproxy.test import tflow
from mitmproxy.test import tutils


class TestDisableH2CleartextUpgrade:
    def test_upgrade(self):
        with taddons.context() as tctx:
            a = disable_h2c.DisableH2C()
            tctx.configure(a)

            f = tflow.tflow()
            f.request.headers["upgrade"] = "h2c"
            f.request.headers["connection"] = "foo"
            f.request.headers["http2-settings"] = "bar"

            a.request(f)
            assert "upgrade" not in f.request.headers
            assert "connection" not in f.request.headers
            assert "http2-settings" not in f.request.headers

    def test_upgrade_case_insensitive(self):
        with taddons.context() as tctx:
            a = disable_h2c.DisableH2C()
            tctx.configure(a)

            f = tflow.tflow()
            f.request.headers["upgrade"] = "H2C"
            f.request.headers["connection"] = "Upgrade, HTTP2-Settings"
            f.request.headers["http2-settings"] = "bar"

            a.request(f)
            assert "upgrade" not in f.request.headers
            assert "connection" not in f.request.headers
            assert "http2-settings" not in f.request.headers

    def test_upgrade_multi_protocol(self):
        with taddons.context() as tctx:
            a = disable_h2c.DisableH2C()
            tctx.configure(a)

            f = tflow.tflow()
            f.request.headers["upgrade"] = "h2c, TLS/1.2"
            f.request.headers["connection"] = "Upgrade, HTTP2-Settings"
            f.request.headers["http2-settings"] = "bar"

            a.request(f)
            assert f.request.headers["upgrade"] == "TLS/1.2"
            assert "connection" in f.request.headers
            assert "http2-settings" not in f.request.headers

    def test_prior_knowledge(self):
        with taddons.context() as tctx:
            a = disable_h2c.DisableH2C()
            tctx.configure(a)

            f = tflow.tflow()
            f.request = tutils.treq(
                method=b"PRI",
                path=b"*",
                http_version=b"HTTP/2.0",
            )
            f.intercept()

            a.request(f)
            assert not f.killable
            assert f.error.msg == flow.Error.KILLED_MESSAGE

    def test_non_killable_flows(self):
        with taddons.context() as tctx:
            a = disable_h2c.DisableH2C()
            tctx.configure(a)

            f = tflow.tflow()
            f.request = tutils.treq(
                method=b"PRI",
                path=b"*",
                http_version=b"HTTP/2.0",
            )
            f.kill()

            a.request(f)
