from pathlib import Path

from mitmproxy import certs
from mitmproxy import connection
from mitmproxy import tls
from mitmproxy.addons import boringfail
from mitmproxy.addons import boringfail_cert
from mitmproxy.addons import tlsconfig
from mitmproxy.net import tls as net_tls
from mitmproxy.proxy import context
from mitmproxy.proxy.layers import modes
from mitmproxy.test import taddons


def _ctx(opts):
    return context.Context(
        connection.Client(
            peername=("client", 1234),
            sockname=("127.0.0.1", 8080),
            timestamp_start=1605699329,
        ),
        opts,
    )


def _trusted_leaf(tdata) -> certs.Cert:
    return certs.Cert.from_pem(
        Path(
            tdata.path("mitmproxy/net/data/verificationcerts/trusted-leaf.crt")
        ).read_bytes()
    )


def test_host_for_client():
    ta = boringfail.Boringfail()
    with taddons.context(ta, tlsconfig.TlsConfig()) as tctx:
        ctx = _ctx(tctx.options)
        tls_start = tls.TlsData(ctx.client, context=ctx)

        ctx.client.sni = " Client.Example. "
        assert ta._host_for_client(tls_start) == "client.example"

        ctx.client.sni = ""
        ctx.server.sni = "Server.Example."
        assert ta._host_for_client(tls_start) == "server.example"

        ctx.server.sni = ""
        ctx.server.address = ("Addr.Example.", 443)
        assert ta._host_for_client(tls_start) == "addr.example"

        ctx.server.address = None
        assert ta._host_for_client(tls_start) == ""


async def test_tls_start_client_noop():
    ta = boringfail.Boringfail()
    with taddons.context(ta, tlsconfig.TlsConfig()) as tctx:
        ctx = _ctx(tctx.options)
        ctx.client.sni = "example.com"

        # disabled by default
        tls_start = tls.TlsData(ctx.client, context=ctx)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is None

        tctx.configure(ta, boringfail=True)

        # a preexisting SSL connection is not overwritten
        sentinel = object()
        tls_start = tls.TlsData(ctx.client, context=ctx)
        tls_start.ssl_conn = sentinel
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is sentinel

        # DTLS is not supported
        tls_start = tls.TlsData(ctx.client, context=ctx, is_dtls=True)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is None

        # no host available
        ctx.client.sni = ""
        ctx.server.sni = ""
        ctx.server.address = None
        tls_start = tls.TlsData(ctx.client, context=ctx)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is None


async def test_tls_start_client_success(tdata, tmp_path, monkeypatch):
    ta = boringfail.Boringfail()
    tc = tlsconfig.TlsConfig()
    calls = []
    original_build_chain_file = boringfail_cert.build_chain_file

    def counting_build_chain_file(*args, **kwargs):
        calls.append((args, kwargs))
        return original_build_chain_file(*args, **kwargs)

    monkeypatch.setattr(boringfail_cert, "build_chain_file", counting_build_chain_file)
    with taddons.context(ta, tc) as tctx:
        tctx.configure(ta, confdir=str(tmp_path), boringfail=True)
        assert tc.certstore is not None

        ctx = _ctx(tctx.options)
        ctx.client.sni = "example.com"
        ctx.server.address = ("example.com", 443)
        ctx.server.certificate_list = [_trusted_leaf(tdata)]
        ctx.server.alpn = b"h2"
        tls_start = tls.TlsData(ctx.client, context=ctx)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is not None
        assert calls[0][1]["genuine_chain"] is not None
        assert calls[0][1]["port"] == 443
        app_data = tls_start.ssl_conn.get_app_data()
        assert app_data["client_alpn"] is None
        assert app_data["server_alpn"] == b"h2"

        chain_file = (
            tmp_path
            / "boringfail"
            / f"{boringfail_cert.cache_name('example.com')}-443.pem"
        )
        assert chain_file.is_file()
        assert chain_file.read_bytes().count(b"-----BEGIN CERTIFICATE-----") == 2

        # The chain file is cached per host/port for the lifetime of the addon.
        tls_start = tls.TlsData(ctx.client, context=ctx)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is not None
        assert len(calls) == 1

        # Secure web proxy mode forces HTTP/1.1 ALPN.
        ctx.layers = [modes.HttpProxy(ctx), 123]
        tls_start = tls.TlsData(ctx.client, context=ctx)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is not None
        assert tls_start.ssl_conn.get_app_data()["client_alpn"] == b"http/1.1"

        # Configured client ciphers are copied to the connection.
        tctx.configure(ta, ciphers_client="ECDHE-ECDSA-AES128-GCM-SHA256")
        ctx.client.cipher_list = []
        tls_start = tls.TlsData(ctx.client, context=ctx)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is not None
        assert ctx.client.cipher_list == ["ECDHE-ECDSA-AES128-GCM-SHA256"]

        # Chain files are cached per host and port.
        ctx.server.address = ("example.com", 8443)
        tls_start = tls.TlsData(ctx.client, context=ctx)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is not None
        assert len(calls) == 2
        assert (
            tmp_path
            / "boringfail"
            / f"{boringfail_cert.cache_name('example.com')}-8443.pem"
        ).is_file()


async def test_tls_start_client_without_tlsconfig(tdata, tmp_path):
    ta = boringfail.Boringfail()
    with taddons.context(ta) as tctx:
        for name, typespec, default in [
            ("tls_version_client_min", str, net_tls.DEFAULT_MIN_VERSION.name),
            ("tls_version_client_max", str, net_tls.DEFAULT_MAX_VERSION.name),
            ("tls_ecdh_curve_client", str | None, None),
            ("request_client_cert", bool, False),
            ("ciphers_client", str | None, None),
        ]:
            tctx.options.add_option(name, typespec, default, "")
        tctx.configure(ta, confdir=str(tmp_path), boringfail=True)

        ctx = _ctx(tctx.options)
        ctx.client.sni = "example.com"
        ctx.server.address = None
        ctx.server.certificate_list = [_trusted_leaf(tdata)]
        tls_start = tls.TlsData(ctx.client, context=ctx)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is not None

        chain_file = (
            tmp_path
            / "boringfail"
            / f"{boringfail_cert.cache_name('example.com')}-443.pem"
        )
        assert chain_file.is_file()


async def test_tls_start_client_setup_failure(tmp_path, monkeypatch, caplog):
    ta = boringfail.Boringfail()
    with taddons.context(ta, tlsconfig.TlsConfig()) as tctx:
        tctx.configure(ta, confdir=str(tmp_path), boringfail=True)
        calls = []

        def fail_build_chain_file(*args, **kwargs):
            calls.append((args, kwargs))
            raise RuntimeError("boom")

        monkeypatch.setattr(boringfail_cert, "build_chain_file", fail_build_chain_file)

        ctx = _ctx(tctx.options)
        ctx.client.sni = "example.com"
        ctx.server.address = ("example.com", 443)
        tls_start = tls.TlsData(ctx.client, context=ctx)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is None
        assert "CVE-2026-114015 setup failed for example.com" in caplog.text

        # Failed hosts are negatively cached and not retried on every connection.
        tls_start = tls.TlsData(ctx.client, context=ctx)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is None
        assert len(calls) == 1


async def test_tls_start_client_context_failure(tmp_path, monkeypatch, caplog):
    ta = boringfail.Boringfail()
    with taddons.context(ta, tlsconfig.TlsConfig()) as tctx:
        tctx.configure(ta, confdir=str(tmp_path), boringfail=True)

        chain_file = tmp_path / "chain.pem"
        chain_file.write_bytes(b"")
        seen = {}

        def fake_build_chain_file(
            host, key, cache_dir, *, genuine_chain=None, port=443
        ):
            seen["host"] = host
            seen["genuine_chain"] = genuine_chain
            seen["port"] = port
            return chain_file

        monkeypatch.setattr(boringfail_cert, "build_chain_file", fake_build_chain_file)

        def fail_create_context(*args, **kwargs):
            raise RuntimeError("bad context")

        monkeypatch.setattr(
            boringfail.net_tls, "create_client_proxy_context", fail_create_context
        )

        ctx = _ctx(tctx.options)
        ctx.client.sni = "example.com"
        ctx.server.address = ("example.com", 443)
        tls_start = tls.TlsData(ctx.client, context=ctx)
        await ta.tls_start_client(tls_start)
        assert tls_start.ssl_conn is None
        assert seen == {
            "host": "example.com",
            "genuine_chain": None,
            "port": 443,
        }
        assert "CVE-2026-114015 TLS context failed for example.com" in caplog.text
