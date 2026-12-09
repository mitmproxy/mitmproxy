import ssl
import sys
import time
from logging import DEBUG
from logging import WARNING

import pytest
from OpenSSL import SSL

from mitmproxy import connection
from mitmproxy.connection import ConnectionState
from mitmproxy.connection import Server
from mitmproxy.proxy import commands
from mitmproxy.proxy import context
from mitmproxy.proxy import events
from mitmproxy.proxy import layer
from mitmproxy.proxy.layers import tls
from mitmproxy.tls import ClientHelloData
from mitmproxy.tls import TlsData
from mitmproxy.utils import data
from test.mitmproxy.proxy import tutils
from test.mitmproxy.proxy.tutils import BytesMatching
from test.mitmproxy.proxy.tutils import Placeholder
from test.mitmproxy.proxy.tutils import StrMatching

tlsdata = data.Data(__name__)


def test_record_contents():
    data = bytes.fromhex("1603010002beef1603010001ff")
    assert list(tls.handshake_record_contents(data)) == [b"\xbe\xef", b"\xff"]
    for i in range(6):
        assert list(tls.handshake_record_contents(data[:i])) == []


def test_record_contents_err():
    with pytest.raises(ValueError, match="Expected TLS record"):
        next(tls.handshake_record_contents(b"GET /error"))

    empty_record = bytes.fromhex("1603010000")
    with pytest.raises(ValueError, match="Record must not be empty"):
        next(tls.handshake_record_contents(empty_record))


client_hello_no_extensions = bytes.fromhex(
    "0100006103015658a756ab2c2bff55f636814deac086b7ca56b65058c7893ffc6074f5245f70205658a75475103a152637"
    "78e1bb6d22e8bbd5b6b0a3a59760ad354e91ba20d353001a0035002f000a000500040009000300060008006000"
    "61006200640100"
)
client_hello_with_extensions = bytes.fromhex(
    "16030300bb"  # record layer
    "010000b7"  # handshake layer
    "03033b70638d2523e1cba15f8364868295305e9c52aceabda4b5147210abc783e6e1000022c02bc02fc02cc030"
    "cca9cca8cc14cc13c009c013c00ac014009c009d002f0035000a0100006cff0100010000000010000e00000b65"
    "78616d706c652e636f6d0017000000230000000d00120010060106030501050304010403020102030005000501"
    "00000000001200000010000e000c02683208687474702f312e3175500000000b00020100000a00080006001d00"
    "170018"
)


def test_get_client_hello():
    single_record = bytes.fromhex("1603010065") + client_hello_no_extensions
    assert tls.get_client_hello(single_record) == client_hello_no_extensions

    split_over_two_records = (
        bytes.fromhex("1603010020")
        + client_hello_no_extensions[:32]
        + bytes.fromhex("1603010045")
        + client_hello_no_extensions[32:]
    )
    assert tls.get_client_hello(split_over_two_records) == client_hello_no_extensions

    incomplete = split_over_two_records[:42]
    assert tls.get_client_hello(incomplete) is None


def test_parse_client_hello():
    assert tls.parse_client_hello(client_hello_with_extensions).sni == "example.com"
    assert tls.parse_client_hello(client_hello_with_extensions[:50]) is None
    with pytest.raises(ValueError):
        tls.parse_client_hello(
            client_hello_with_extensions[:183] + b"\x00\x00\x00\x00\x00\x00\x00\x00\x00"
        )


class SSLTest:
    """Helper container for Python's builtin SSL object."""

    def __init__(
        self,
        server_side: bool = False,
        alpn: list[str] | None = None,
        sni: bytes | None = b"example.mitmproxy.org",
        max_ver: ssl.TLSVersion | None = None,
        post_handshake_auth: bool = False,
    ):
        self.inc = ssl.MemoryBIO()
        self.out = ssl.MemoryBIO()
        self.ctx = ssl.SSLContext(
            ssl.PROTOCOL_TLS_SERVER if server_side else ssl.PROTOCOL_TLS_CLIENT
        )

        self.ctx.verify_mode = ssl.CERT_OPTIONAL
        self.ctx.post_handshake_auth = post_handshake_auth
        self.ctx.load_verify_locations(
            cafile=tlsdata.path("../../net/data/verificationcerts/trusted-root.crt"),
        )

        if alpn:
            self.ctx.set_alpn_protocols(alpn)
        if server_side:
            if sni == b"192.0.2.42":
                filename = "trusted-leaf-ip"
            else:
                filename = "trusted-leaf"
            self.ctx.load_cert_chain(
                certfile=tlsdata.path(
                    f"../../net/data/verificationcerts/{filename}.crt"
                ),
                keyfile=tlsdata.path(
                    f"../../net/data/verificationcerts/{filename}.key"
                ),
            )
        if max_ver:
            self.ctx.maximum_version = max_ver

        self.obj = self.ctx.wrap_bio(
            self.inc,
            self.out,
            server_hostname=None if server_side else sni,
            server_side=server_side,
        )

    def bio_write(self, buf: bytes) -> int:
        return self.inc.write(buf)

    def bio_read(self, bufsize: int = 2**16) -> bytes:
        return self.out.read(bufsize)

    def do_handshake(self) -> None:
        return self.obj.do_handshake()


def _test_echo(
    playbook: tutils.Playbook, tssl: SSLTest, conn: connection.Connection
) -> None:
    tssl.obj.write(b"Hello World")
    data = tutils.Placeholder(bytes)
    assert (
        playbook
        >> events.DataReceived(conn, tssl.bio_read())
        << commands.SendData(conn, data)
    )
    tssl.bio_write(data())
    assert tssl.obj.read() == b"hello world"


class TlsEchoLayer(tutils.EchoLayer):
    err: str | None = None

    def _handle_event(self, event: events.Event) -> layer.CommandGenerator[None]:
        if isinstance(event, events.DataReceived) and event.data == b"open-connection":
            err = yield commands.OpenConnection(self.context.server)
            if err:
                yield commands.SendData(
                    event.connection, f"open-connection failed: {err}".encode()
                )
        else:
            yield from super()._handle_event(event)


def finish_handshake(
    playbook: tutils.Playbook, conn: connection.Connection, tssl: SSLTest
):
    data = tutils.Placeholder(bytes)
    tls_hook_data = tutils.Placeholder(TlsData)
    if isinstance(conn, connection.Client):
        established_hook = tls.TlsEstablishedClientHook(tls_hook_data)
    else:
        established_hook = tls.TlsEstablishedServerHook(tls_hook_data)
    assert (
        playbook
        >> events.DataReceived(conn, tssl.bio_read())
        << established_hook
        >> tutils.reply()
        << commands.SendData(conn, data)
    )
    assert tls_hook_data().conn.error is None
    tssl.bio_write(data())


def reply_tls_start_client(alpn: bytes | None = None, *args, **kwargs) -> tutils.reply:
    """
    Helper function to simplify the syntax for tls_start_client hooks.
    """

    def make_client_conn(tls_start: TlsData) -> None:
        # ssl_context = SSL.Context(Method.TLS_METHOD)
        # ssl_context.set_min_proto_version(SSL.TLS1_3_VERSION)
        ssl_context = SSL.Context(SSL.SSLv23_METHOD)
        ssl_context.set_options(
            SSL.OP_NO_SSLv3 | SSL.OP_NO_TLSv1 | SSL.OP_NO_TLSv1_1 | SSL.OP_NO_TLSv1_2
        )
        ssl_context.use_privatekey_file(
            tlsdata.path("../../net/data/verificationcerts/trusted-leaf.key")
        )
        ssl_context.use_certificate_chain_file(
            tlsdata.path("../../net/data/verificationcerts/trusted-leaf.crt")
        )
        if alpn is not None:
            ssl_context.set_alpn_select_callback(lambda conn, protos: alpn)

        tls_start.ssl_conn = SSL.Connection(ssl_context)
        tls_start.ssl_conn.set_accept_state()

    return tutils.reply(*args, side_effect=make_client_conn, **kwargs)


def reply_tls_start_server(
    alpn: bytes | None = None, client_cert: bool = False, *args, **kwargs
) -> tutils.reply:
    """
    Helper function to simplify the syntax for tls_start_server hooks.
    """

    def make_server_conn(tls_start: TlsData) -> None:
        # ssl_context = SSL.Context(Method.TLS_METHOD)
        # ssl_context.set_min_proto_version(SSL.TLS1_3_VERSION)
        ssl_context = SSL.Context(SSL.SSLv23_METHOD)
        ssl_context.set_options(
            SSL.OP_NO_SSLv3 | SSL.OP_NO_TLSv1 | SSL.OP_NO_TLSv1_1 | SSL.OP_NO_TLSv1_2
        )
        ssl_context.load_verify_locations(
            cafile=tlsdata.path("../../net/data/verificationcerts/trusted-root.crt")
        )
        if alpn is not None:
            ssl_context.set_alpn_protos([alpn])
        ssl_context.set_verify(SSL.VERIFY_PEER)

        if client_cert:
            ssl_context.use_privatekey_file(
                tlsdata.path("../../net/data/verificationcerts/trusted-client-cert.pem")
            )
            ssl_context.use_certificate_file(
                tlsdata.path("../../net/data/verificationcerts/trusted-client-cert.pem")
            )
            SSL._lib.SSL_CTX_set_post_handshake_auth(ssl_context._context, 1)

        tls_start.ssl_conn = SSL.Connection(ssl_context)
        tls_start.ssl_conn.set_connect_state()
        # Set SNI
        tls_start.ssl_conn.set_tlsext_host_name(tls_start.conn.sni.encode())

        # Manually enable hostname verification.
        # Recent OpenSSL versions provide slightly nicer ways to do this, but they are not exposed in
        # cryptography and likely a PITA to add.
        # https://wiki.openssl.org/index.php/Hostname_validation
        param = SSL._lib.SSL_get0_param(tls_start.ssl_conn._ssl)
        # Common Name matching is disabled in both Chrome and Firefox, so we should disable it, too.
        # https://www.chromestatus.com/feature/4981025180483584
        SSL._lib.X509_VERIFY_PARAM_set_hostflags(
            param,
            SSL._lib.X509_CHECK_FLAG_NO_PARTIAL_WILDCARDS
            | SSL._lib.X509_CHECK_FLAG_NEVER_CHECK_SUBJECT,
        )
        SSL._openssl_assert(
            SSL._lib.X509_VERIFY_PARAM_set1_host(param, tls_start.conn.sni.encode(), 0)
            == 1
        )

    return tutils.reply(*args, side_effect=make_server_conn, **kwargs)


class TestServerTLS:
    def test_repr(self, tctx):
        assert repr(tls.ServerTLSLayer(tctx))

    def test_not_connected(self, tctx: context.Context):
        """Test that we don't do anything if no server connection exists."""
        layer = tls.ServerTLSLayer(tctx)
        layer.child_layer = TlsEchoLayer(tctx)

        assert (
            tutils.Playbook(layer)
            >> events.DataReceived(tctx.client, b"Hello World")
            << commands.SendData(tctx.client, b"hello world")
        )

    def test_simple(self, tctx):
        playbook = tutils.Playbook(tls.ServerTLSLayer(tctx))
        tctx.server.address = ("example.mitmproxy.org", 443)
        tctx.server.state = ConnectionState.OPEN
        tctx.server.sni = "example.mitmproxy.org"

        tssl = SSLTest(server_side=True)

        # send ClientHello, receive ClientHello
        data = tutils.Placeholder(bytes)
        assert (
            playbook
            << tls.TlsStartServerHook(tutils.Placeholder())
            >> reply_tls_start_server()
            << commands.SendData(tctx.server, data)
        )
        tssl.bio_write(data())
        with pytest.raises(ssl.SSLWantReadError):
            tssl.do_handshake()

        # finish handshake (mitmproxy)
        finish_handshake(playbook, tctx.server, tssl)

        # finish handshake (locally)
        tssl.do_handshake()
        playbook >> events.DataReceived(tctx.server, tssl.bio_read())
        playbook << None
        assert playbook

        assert tctx.server.tls_established

        # Echo
        assert (
            playbook
            >> events.DataReceived(tctx.client, b"foo")
            << layer.NextLayerHook(tutils.Placeholder())
            >> tutils.reply_next_layer(TlsEchoLayer)
            << commands.SendData(tctx.client, b"foo")
        )
        _test_echo(playbook, tssl, tctx.server)

        with pytest.raises(ssl.SSLWantReadError):
            tssl.obj.unwrap()
        assert (
            playbook
            >> events.DataReceived(tctx.server, tssl.bio_read())
            << commands.CloseConnection(tctx.server)
            >> events.ConnectionClosed(tctx.server)
            << None
        )

    def test_untrusted_cert(self, tctx):
        """If the certificate is not trusted, we should fail."""
        playbook = tutils.Playbook(tls.ServerTLSLayer(tctx))
        tctx.server.address = ("wrong.host.mitmproxy.org", 443)
        tctx.server.sni = "wrong.host.mitmproxy.org"

        tssl = SSLTest(server_side=True)

        # send ClientHello
        data = tutils.Placeholder(bytes)
        assert (
            playbook
            >> events.DataReceived(tctx.client, b"open-connection")
            << layer.NextLayerHook(tutils.Placeholder())
            >> tutils.reply_next_layer(TlsEchoLayer)
            << commands.OpenConnection(tctx.server)
            >> tutils.reply(None)
            << tls.TlsStartServerHook(tutils.Placeholder())
            >> reply_tls_start_server()
            << commands.SendData(tctx.server, data)
        )

        # receive ServerHello, finish client handshake
        tssl.bio_write(data())
        with pytest.raises(ssl.SSLWantReadError):
            tssl.do_handshake()

        tls_hook_data = tutils.Placeholder(TlsData)
        assert (
            playbook
            >> events.DataReceived(tctx.server, tssl.bio_read())
            << commands.Log(
                # different casing in OpenSSL < 3.0
                StrMatching(
                    "Server TLS handshake failed. Certificate verify failed: [Hh]ostname mismatch"
                ),
                WARNING,
            )
            << tls.TlsFailedServerHook(tls_hook_data)
            >> tutils.reply()
            << commands.CloseConnection(tctx.server)
            << commands.SendData(
                tctx.client,
                # different casing in OpenSSL < 3.0
                BytesMatching(
                    b"open-connection failed: Certificate verify failed: [Hh]ostname mismatch"
                ),
            )
        )
        assert (
            tls_hook_data().conn.error.lower()
            == "Certificate verify failed: Hostname mismatch".lower()
        )
        assert not tctx.server.tls_established

    def test_remote_speaks_no_tls(self, tctx):
        playbook = tutils.Playbook(tls.ServerTLSLayer(tctx))
        tctx.server.state = ConnectionState.OPEN
        tctx.server.sni = "example.mitmproxy.org"

        # send ClientHello, receive random garbage back
        data = tutils.Placeholder(bytes)
        tls_hook_data = tutils.Placeholder(TlsData)
        assert (
            playbook
            << tls.TlsStartServerHook(tutils.Placeholder())
            >> reply_tls_start_server()
            << commands.SendData(tctx.server, data)
            >> events.DataReceived(tctx.server, b"HTTP/1.1 404 Not Found\r\n")
            << commands.Log(
                "Server TLS handshake failed. The remote server does not speak TLS.",
                WARNING,
            )
            << tls.TlsFailedServerHook(tls_hook_data)
            >> tutils.reply()
            << commands.CloseConnection(tctx.server)
        )
        assert tls_hook_data().conn.error == "The remote server does not speak TLS."

    def test_unsupported_protocol(self, tctx: context.Context):
        """Test the scenario where the server only supports an outdated TLS version by default."""
        playbook = tutils.Playbook(tls.ServerTLSLayer(tctx))
        tctx.server.address = ("example.mitmproxy.org", 443)
        tctx.server.state = ConnectionState.OPEN
        tctx.server.sni = "example.mitmproxy.org"

        # noinspection PyTypeChecker
        tssl = SSLTest(server_side=True, max_ver=ssl.TLSVersion.TLSv1_2)

        # send ClientHello
        data = tutils.Placeholder(bytes)
        assert (
            playbook
            << tls.TlsStartServerHook(tutils.Placeholder())
            >> reply_tls_start_server()
            << commands.SendData(tctx.server, data)
        )

        # receive ServerHello
        tssl.bio_write(data())
        with pytest.raises(ssl.SSLError):
            tssl.do_handshake()

        # send back error
        tls_hook_data = tutils.Placeholder(TlsData)
        assert (
            playbook
            >> events.DataReceived(tctx.server, tssl.bio_read())
            << commands.Log(
                "Server TLS handshake failed. The remote server and mitmproxy cannot agree on a TLS version"
                " to use. You may need to adjust mitmproxy's tls_version_server_min option.",
                WARNING,
            )
            << tls.TlsFailedServerHook(tls_hook_data)
            >> tutils.reply()
            << commands.CloseConnection(tctx.server)
        )
        assert tls_hook_data().conn.error

    def test_post_handshake_authentication(self, tctx):
        playbook = tutils.Playbook(tls.ServerTLSLayer(tctx))
        tctx.server.address = ("example.mitmproxy.org", 443)
        tctx.server.state = ConnectionState.OPEN
        tctx.server.sni = "example.mitmproxy.org"

        tssl = SSLTest(server_side=True, post_handshake_auth=True)

        # send ClientHello, receive ClientHello
        data = tutils.Placeholder(bytes)
        assert (
            playbook
            << tls.TlsStartServerHook(tutils.Placeholder())
            >> reply_tls_start_server(client_cert=True)
            << commands.SendData(tctx.server, data)
        )
        tssl.bio_write(data())
        with pytest.raises(ssl.SSLWantReadError):
            tssl.do_handshake()

        # finish handshake (mitmproxy)
        finish_handshake(playbook, tctx.server, tssl)

        # finish handshake (locally)
        tssl.do_handshake()
        playbook >> events.DataReceived(tctx.server, tssl.bio_read())
        playbook << None
        assert playbook

        assert tctx.server.tls_established
        if sys.version_info >= (3, 13):
            assert not tssl.obj.get_verified_chain()

        tssl.obj.verify_client_post_handshake()
        with pytest.raises(ssl.SSLWantReadError):
            tssl.obj.read(42)
        cert_request = tssl.bio_read()
        assert cert_request
        client_cert = Placeholder(bytes)
        assert (
            playbook
            >> events.DataReceived(tctx.server, cert_request)
            << commands.SendData(tctx.server, client_cert)
        )
        tssl.bio_write(client_cert())
        with pytest.raises(ssl.SSLWantReadError):
            tssl.obj.read(42)
        if sys.version_info >= (3, 13):
            assert tssl.obj.get_verified_chain()


def make_client_tls_layer(
    tctx: context.Context, **kwargs
) -> tuple[tutils.Playbook, tls.ClientTLSLayer, SSLTest]:
    # This is a bit contrived as the client layer expects a server layer as parent.
    # We also set child layers manually to avoid NextLayer noise.
    server_layer = tls.ServerTLSLayer(tctx)
    client_layer = tls.ClientTLSLayer(tctx)
    server_layer.child_layer = client_layer
    client_layer.child_layer = TlsEchoLayer(tctx)
    playbook = tutils.Playbook(server_layer)

    # Add some server config, this is needed anyways.
    tctx.server.__dict__["address"] = (
        "example.mitmproxy.org",
        443,
    )  # .address fails because connection is open
    tctx.server.sni = "example.mitmproxy.org"

    tssl_client = SSLTest(**kwargs)
    # Start handshake.
    with pytest.raises(ssl.SSLWantReadError):
        tssl_client.do_handshake()

    return playbook, client_layer, tssl_client


class TestClientTLS:
    def test_client_only(self, tctx: context.Context):
        """Test TLS with client only"""
        playbook, client_layer, tssl_client = make_client_tls_layer(tctx)
        client_layer.debug = "  "
        assert not tctx.client.tls_established

        # Send ClientHello, receive ServerHello
        data = tutils.Placeholder(bytes)
        assert (
            playbook
            >> events.DataReceived(tctx.client, tssl_client.bio_read())
            << tls.TlsClienthelloHook(tutils.Placeholder())
            >> tutils.reply()
            << tls.TlsStartClientHook(tutils.Placeholder())
            >> reply_tls_start_client()
            << commands.SendData(tctx.client, data)
        )
        tssl_client.bio_write(data())
        tssl_client.do_handshake()
        # Finish Handshake
        finish_handshake(playbook, tctx.client, tssl_client)

        assert tssl_client.obj.getpeercert(True)
        assert tctx.client.tls_established

        # Echo
        _test_echo(playbook, tssl_client, tctx.client)
        other_server = Server(address=None)
        assert (
            playbook
            >> events.DataReceived(other_server, b"Plaintext")
            << commands.SendData(other_server, b"plaintext")
        )

    @pytest.mark.parametrize("server_state", ["open", "closed"])
    def test_server_required(self, tctx, server_state):
        """
        Test the scenario where a server connection is required (for example, because of an unknown ALPN)
        to establish TLS with the client.
        """
        if server_state == "open":
            tctx.server.state = ConnectionState.OPEN
        tssl_server = SSLTest(server_side=True, alpn=["quux"])
        playbook, client_layer, tssl_client = make_client_tls_layer(tctx, alpn=["quux"])

        # We should now get instructed to open a server connection.
        data = tutils.Placeholder(bytes)

        def require_server_conn(client_hello: ClientHelloData) -> None:
            client_hello.establish_server_tls_first = True

        (
            playbook
            >> events.DataReceived(tctx.client, tssl_client.bio_read())
            << tls.TlsClienthelloHook(tutils.Placeholder())
            >> tutils.reply(side_effect=require_server_conn)
        )
        if server_state == "closed":
            playbook << commands.OpenConnection(tctx.server)
            playbook >> tutils.reply(None)
        assert (
            playbook
            << tls.TlsStartServerHook(tutils.Placeholder())
            >> reply_tls_start_server(alpn=b"quux")
            << commands.SendData(tctx.server, data)
        )

        # Establish TLS with the server...
        tssl_server.bio_write(data())
        with pytest.raises(ssl.SSLWantReadError):
            tssl_server.do_handshake()

        data = tutils.Placeholder(bytes)
        assert (
            playbook
            >> events.DataReceived(tctx.server, tssl_server.bio_read())
            << tls.TlsEstablishedServerHook(tutils.Placeholder())
            >> tutils.reply()
            << commands.SendData(tctx.server, data)
            << tls.TlsStartClientHook(tutils.Placeholder())
        )
        tssl_server.bio_write(data())
        assert tctx.server.tls_established
        # Server TLS is established, we can now reply to the client handshake...

        data = tutils.Placeholder(bytes)
        assert (
            playbook
            >> reply_tls_start_client(alpn=b"quux")
            << commands.SendData(tctx.client, data)
        )
        tssl_client.bio_write(data())
        tssl_client.do_handshake()
        finish_handshake(playbook, tctx.client, tssl_client)

        # Both handshakes completed!
        assert tctx.client.tls_established
        assert tctx.server.tls_established
        assert tctx.server.sni == tctx.client.sni
        assert tctx.client.alpn == b"quux"
        assert tctx.server.alpn == b"quux"
        _test_echo(playbook, tssl_server, tctx.server)
        _test_echo(playbook, tssl_client, tctx.client)

    @pytest.mark.parametrize("server_state", ["open", "closed"])
    def test_passthrough_from_clienthello(self, tctx, server_state):
        """
        Test the scenario where the connection is moved to passthrough mode in the tls_clienthello hook.
        """
        if server_state == "open":
            tctx.server.timestamp_start = time.time()
            tctx.server.state = ConnectionState.OPEN

        playbook, client_layer, tssl_client = make_client_tls_layer(tctx, alpn=["quux"])

        def make_passthrough(client_hello: ClientHelloData) -> None:
            client_hello.ignore_connection = True

        client_hello = tssl_client.bio_read()
        (
            playbook
            >> events.DataReceived(tctx.client, client_hello)
            << tls.TlsClienthelloHook(tutils.Placeholder())
            >> tutils.reply(side_effect=make_passthrough)
        )
        if server_state == "closed":
            playbook << commands.OpenConnection(tctx.server)
            playbook >> tutils.reply(None)
        assert (
            playbook
            << commands.SendData(tctx.server, client_hello)  # passed through unmodified
            >> events.DataReceived(
                tctx.server, b"ServerHello"
            )  # and the same for the serverhello.
            << commands.SendData(tctx.client, b"ServerHello")
        )

    def test_cannot_parse_clienthello(self, tctx: context.Context):
        """Test the scenario where we cannot parse the ClientHello"""
        playbook, client_layer, tssl_client = make_client_tls_layer(tctx)
        tls_hook_data = tutils.Placeholder(TlsData)

        invalid = b"\x16\x03\x01\x00\x00"

        assert (
            playbook
            >> events.DataReceived(tctx.client, invalid)
            << commands.Log(
                f"Client TLS handshake failed. Cannot parse ClientHello: {invalid.hex()}",
                level=WARNING,
            )
            << tls.TlsFailedClientHook(tls_hook_data)
            >> tutils.reply()
            << commands.CloseConnection(tctx.client)
        )
        assert tls_hook_data().conn.error
        assert not tctx.client.tls_established

        # Make sure that an active server connection does not cause child layers to spawn.
        client_layer.debug = ""
        assert (
            playbook
            >> events.DataReceived(Server(address=None), b"data on other stream")
            << commands.Log(">> DataReceived(server, b'data on other stream')", DEBUG)
            << commands.Log(
                "[tls] Swallowing DataReceived(server, b'data on other stream') as handshake failed.",
                DEBUG,
            )
        )

    def test_mitmproxy_ca_is_untrusted(self, tctx: context.Context):
        """Test the scenario where the client doesn't trust the mitmproxy CA."""
        playbook, client_layer, tssl_client = make_client_tls_layer(
            tctx, sni=b"wrong.host.mitmproxy.org"
        )
        playbook.logs = True

        data = tutils.Placeholder(bytes)
        assert (
            playbook
            >> events.DataReceived(tctx.client, tssl_client.bio_read())
            << tls.TlsClienthelloHook(tutils.Placeholder())
            >> tutils.reply()
            << tls.TlsStartClientHook(tutils.Placeholder())
            >> reply_tls_start_client()
            << commands.SendData(tctx.client, data)
        )
        tssl_client.bio_write(data())
        with pytest.raises(ssl.SSLCertVerificationError):
            tssl_client.do_handshake()
        # Finish Handshake
        tls_hook_data = tutils.Placeholder(TlsData)
        assert (
            playbook
            >> events.DataReceived(tctx.client, tssl_client.bio_read())
            << commands.Log(
                tutils.StrMatching(
                    "Client TLS handshake failed. The client does not trust the proxy's certificate "
                    "for wrong.host.mitmproxy.org"
                ),
                WARNING,
            )
            << tls.TlsFailedClientHook(tls_hook_data)
            >> tutils.reply()
            << commands.CloseConnection(tctx.client)
            >> events.ConnectionClosed(tctx.client)
        )
        assert not tctx.client.tls_established
        assert tls_hook_data().conn.error

    @pytest.mark.parametrize(
        "close_at", ["tls_clienthello", "tls_start_client", "handshake"]
    )
    def test_immediate_disconnect(self, tctx: context.Context, close_at):
        """Test the scenario where the client is disconnecting during the handshake.
        This may happen because they are not interested in the connection anymore, or because they do not like
        the proxy certificate."""
        playbook, client_layer, tssl_client = make_client_tls_layer(
            tctx, sni=b"wrong.host.mitmproxy.org"
        )
        playbook.logs = True
        tls_hook_data = tutils.Placeholder(TlsData)

        playbook >> events.DataReceived(tctx.client, tssl_client.bio_read())
        playbook << tls.TlsClienthelloHook(tutils.Placeholder())

        if close_at == "tls_clienthello":
            assert (
                playbook
                >> events.ConnectionClosed(tctx.client)
                >> tutils.reply(to=-2)
                << tls.TlsStartClientHook(tutils.Placeholder())
                >> reply_tls_start_client()
                << tls.TlsFailedClientHook(tls_hook_data)
                >> tutils.reply()
                << commands.CloseConnection(tctx.client)
            )
            assert tls_hook_data().conn.error
            return

        playbook >> tutils.reply()
        playbook << tls.TlsStartClientHook(tutils.Placeholder())

        if close_at == "tls_start_client":
            assert (
                playbook
                >> events.ConnectionClosed(tctx.client)
                >> reply_tls_start_client(to=-2)
                << tls.TlsFailedClientHook(tls_hook_data)
                >> tutils.reply()
                << commands.CloseConnection(tctx.client)
            )
            assert tls_hook_data().conn.error
            return

        assert (
            playbook
            >> reply_tls_start_client()
            << commands.SendData(tctx.client, tutils.Placeholder())
            >> events.ConnectionClosed(tctx.client)
            << commands.Log(
                "Client TLS handshake failed. The client disconnected during the handshake. "
                "If this happens consistently for wrong.host.mitmproxy.org, this may indicate that the "
                "client does not trust the proxy's certificate."
            )
            << tls.TlsFailedClientHook(tls_hook_data)
            >> tutils.reply()
            << commands.CloseConnection(tctx.client)
        )
        assert tls_hook_data().conn.error

    def test_unsupported_protocol(self, tctx: context.Context):
        """Test the scenario where the client only supports an outdated TLS version by default."""
        playbook, client_layer, tssl_client = make_client_tls_layer(
            tctx, max_ver=ssl.TLSVersion.TLSv1_2
        )
        playbook.logs = True

        tls_hook_data = tutils.Placeholder(TlsData)
        assert (
            playbook
            >> events.DataReceived(tctx.client, tssl_client.bio_read())
            << tls.TlsClienthelloHook(tutils.Placeholder())
            >> tutils.reply()
            << tls.TlsStartClientHook(tutils.Placeholder())
            >> reply_tls_start_client()
            << commands.Log(
                "Client TLS handshake failed. Client and mitmproxy cannot agree on a TLS version to "
                "use. You may need to adjust mitmproxy's tls_version_client_min option.",
                WARNING,
            )
            << tls.TlsFailedClientHook(tls_hook_data)
            >> tutils.reply()
            << commands.CloseConnection(tctx.client)
        )
        assert tls_hook_data().conn.error


def test_dtls_record_contents():
    data = bytes.fromhex("16fefd00000000000000000002beef16fefd00000000000000000001ff")
    assert list(tls.dtls_handshake_record_contents(data)) == [b"\xbe\xef", b"\xff"]
    for i in range(12):
        assert list(tls.dtls_handshake_record_contents(data[:i])) == []


def test__dtls_record_contents_err():
    with pytest.raises(ValueError, match="Expected DTLS record"):
        next(tls.dtls_handshake_record_contents(b"GET /this-will-cause-error"))

    empty_record = bytes.fromhex("16fefd00000000000000000000")
    with pytest.raises(ValueError, match="Record must not be empty"):
        next(tls.dtls_handshake_record_contents(empty_record))


dtls_client_hello_no_extensions = bytes.fromhex(
    "010000360000000000000036fefd62be32f048777da890ddd213b0cb8dc3e2903f88dda1cd5f67808e1169110e840000000"
    "cc02bc02fc00ac014c02cc03001000000"
)
dtls_client_hello_with_extensions = bytes.fromhex(
    "16fefd00000000000000000085"  # record layer
    "010000790000000000000079"  # handshake layer
    "fefd62bf0e0bf809df43e7669197be831919878b1a72c07a584d3c0a8ca6665878010000000cc02bc02fc00ac014c02cc0"
    "3001000043000d0010000e0403050306030401050106010807ff01000100000a00080006001d00170018000b00020100001"
    "7000000000010000e00000b6578616d706c652e636f6d"
)


def test_dtls_get_client_hello():
    single_record = (
        bytes.fromhex("16fefd00000000000000000042") + dtls_client_hello_no_extensions
    )
    assert tls.get_dtls_client_hello(single_record) == dtls_client_hello_no_extensions

    first_fragment = (
        bytes.fromhex("16fefd0000000000000000002c")
        + bytes.fromhex("010000360000000000000020")  # fragment offset 0, length 32
        + dtls_client_hello_no_extensions[12:44]
    )
    second_fragment = (
        bytes.fromhex("16fefd00000000000000010022")
        + bytes.fromhex("010000360000000020000016")  # fragment offset 32, length 22
        + dtls_client_hello_no_extensions[44:]
    )
    split_over_two_records = first_fragment + second_fragment
    assert (
        tls.get_dtls_client_hello(split_over_two_records)
        == dtls_client_hello_no_extensions
    )
    # reordered fragments
    assert (
        tls.get_dtls_client_hello(second_fragment + first_fragment)
        == dtls_client_hello_no_extensions
    )
    # retransmitted fragment
    assert (
        tls.get_dtls_client_hello(first_fragment + first_fragment + second_fragment)
        == dtls_client_hello_no_extensions
    )

    incomplete = split_over_two_records[:42]
    assert tls.get_dtls_client_hello(incomplete) is None
    assert tls.get_dtls_client_hello(first_fragment) is None
    assert tls.get_dtls_client_hello(second_fragment) is None

    with pytest.raises(ValueError, match="Invalid DTLS handshake fragment"):
        tls.get_dtls_client_hello(
            bytes.fromhex("16fefd00000000000000000002") + b"\x01\x00"
        )
    with pytest.raises(ValueError, match="same handshake message"):
        tls.get_dtls_client_hello(
            first_fragment
            + bytes.fromhex("16fefd0000000000000001000c")
            + bytes.fromhex("020000360000000020000000")
        )

    # overlapping fragments: bytes 0-31, then bytes 16-53
    overlapping_fragment = (
        bytes.fromhex("16fefd00000000000000010032")
        + bytes.fromhex("010000360000000010000026")  # fragment offset 16, length 38
        + dtls_client_hello_no_extensions[28:]
    )
    assert (
        tls.get_dtls_client_hello(first_fragment + overlapping_fragment)
        == dtls_client_hello_no_extensions
    )
    assert (
        tls.get_dtls_client_hello(overlapping_fragment + first_fragment)
        == dtls_client_hello_no_extensions
    )

    # a record that is shorter than its fragment_length is an error, not an incomplete hello
    with pytest.raises(ValueError, match="Truncated DTLS handshake fragment"):
        tls.get_dtls_client_hello(
            bytes.fromhex("16fefd00000000000000000020")
            + bytes.fromhex("010000360000000000000020")  # claims 32 bytes, carries 20
            + dtls_client_hello_no_extensions[12:32]
        )
    with pytest.raises(ValueError, match="past the end of the message"):
        tls.get_dtls_client_hello(
            bytes.fromhex("16fefd0000000000000000002c")
            + bytes.fromhex("010000360000000020000020")  # offset 32 + length 32 > 54
            + dtls_client_hello_no_extensions[44:]
            + bytes(10)
        )


def test_dtls_parse_client_hello():
    assert (
        tls.dtls_parse_client_hello(dtls_client_hello_with_extensions).sni
        == "example.com"
    )
    assert tls.dtls_parse_client_hello(dtls_client_hello_with_extensions[:50]) is None
    with pytest.raises(ValueError):
        tls.dtls_parse_client_hello(
            # Server Name Length longer than actual Server Name
            dtls_client_hello_with_extensions[:-16]
            + b"\x00\x0e\x00\x00\x20\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
        )


# DTLS 1.3 ClientHello sent by OpenSSL 4.1.1 (`openssl s_client -dtls1_3 -mtu 1200`).
# Its X25519MLKEM768 key share makes it larger than one datagram, so it is split into
# two handshake fragments, each with its own handshake header (RFC 9147, Section 5.5).
dtls_client_hello_fragmented = bytes.fromhex(
    # datagram 1: record header, handshake header (fragment 0, length 1147), fragment
    "16fefd00000000000000000487"
    "010005ad000000000000047b"
    "fefdf867918cfd44d467da141ee9ca20dd9f68adbc7c8feeb277a850ab8612b210a3000000061302130313010100057d"
    "000a0018001611ec11eb11ee001d0017001e00180019002901000101002300000016000000170000000d004400420905"
    "0906090404030503060308070808081a081b081c0809080a080b08040805080604010501060109110912091309140915"
    "0916091709180919091a091b091c0708002b000302fefc002d00020101003304ea04e811ec04c02b9b41e41747f88c60"
    "16073b2f5441c256ad466a8894e660884c528d1bb386d7b79784a8d550148770adb4ab9262c6c33ce4495c327d4a3646"
    "a0fa0525e1768183bbc1804287bc6a5aa162dbf88dd371a1233716f6610c8ac231c7d877fae74b60d3628048aa7c730a"
    "4d5b8138bb7a925189fa96cb1f1263ccf48c70d20c8995c1f8745b5cd9797411c647b6a1b29a6ee2d8c11cfbaef1c01d"
    "185c3da791865c75524bf0b28b8b7a6b448d41f07916f25b72484238776fe559a14d9ca96c9c3f9a341cdc7967f75187"
    "caa78d4baa854a6343ed6b68dcc42f7424bd44b02c32b92b9525cb76a200596367d5614d469751d84a58991c9612d44a"
    "76268a79f8031fd4683bba1ff9bba3f5db8030cb94f08bb205b59a4ec91371bc2801d4ae3c7a7c70d4b7c2535d8f82b6"
    "03665aee4c1c5549c172e8bab6212787197c834b80e1554a31833357253ce9d812e7c544ff71aefb57c4fb1504b14614"
    "ecb45ebb122517e016fc738ab27ac4a1a1baa4564b49c70697042bfcd71103f20b927b33e1884236aa963233a304a9bd"
    "6e7cbb2f500907d57f562a7e9c732e6b9b894ca33538626bfb2b62d224a8365571c28b6a3ae640453b62fd761ffec967"
    "d21006f045bf1b69032f3ac4e0bbccdf151395ab5ae7c16bfbc66bc1e64571bc45ba8a321fc5a781382abbeb64a095a5"
    "65849d9d72824311a2b74ba22447315e9c3e57d1c0a4e57e22f78e1aa31a6762083450c3ba1c7f46e513ff34a4db0464"
    "8a675ad115291107bb61b9429bb6499de77c063409ded7bf7846235d5051c2f3cecf635436091c50795d306282c69907"
    "3c78651b25689ff67766718eda29a0eef76b2855586e77602f74c6220a502652bf5be9acd04491f347c3d9a39e6e7c3f"
    "b5a1082d6690e79bb27981cbab7cbb27a8039005c42f6685d35cb1907c6f0b3c58bf2405de3302088871bc6c13f2ba3a"
    "be7b1989291a10803c9b852fb28853ec468a922cbc57f9a640f10c275100e27596b7bb2c1e24c46368526544c93e396c"
    "1036c3ab4061ab603edd6bcea2b2b5b89c5022b9c76a1667f0b63ecf9c2ec601c646f24392704abd6584e3c58f347987"
    "885a2b4554a910190e9e70521aea5211466600e12e79c28af5aa7182405ffd68b2d0c81d76b4a99f91abed68cff2ba4c"
    "e5d6cb6a695671b6a7b973a6a7f40ca0a54e69bc6c5aa71e1123287597625af94648829c4b390c4a70c1cbe5ad6147b2"
    "04d1a79fd901c7734f616b22cf9c6c2dc78fbd1183a64a471b3687ca728ebb4a06bc29584ae3a749a489ac14437768a8"
    "a0f466993c48089b2e8e321477b0a021838856ac1106c6cac302c4b8f71b9d7751131c750ec173e4241585"
    # datagram 2: record header, handshake header (fragment 1147, length 306), fragment
    "16fefd0000000000000001013e"
    "010005ad000000047b000132"
    "a43b9166a77e764985d53dff329be490b88635326e3cc8e7d71d538555c7d661f3b06fda52885ea405ba27a4c66c4358"
    "9973088b0f8d8178a707626a7a06b353a5ed23ca25ca166a0131a3ba786c0108690322063b1168687db735ab915bcd23"
    "c723d5387104c6978e7bbcb05a69bca10beeb557f3a285701cb1435c2e7cbb546b8834cc395cc716727c55938ceb4fba"
    "4b4ed203bacf421b12ac1cc60bbe918bb9adda2ac9e85fccc8951ae28aa24201c7eabae976c74d3a32b41372ab93a32f"
    "73fe0ff207f6d982aa2bf3709bc86d3ad16e0e4cb0a126d8c76e35faeb45ae0048c060cb8cdd43a42383e06a35a5ecc8"
    "cb29a2e313aa61875d912566001d0020307bd9e0ef6af3e8dde628baff591d4a93f43c618af90759ba416288fd1d6a29"
    "0000000e000c0000096c6f63616c686f7374"
)


def test_dtls_parse_fragmented_client_hello():
    first_datagram = dtls_client_hello_fragmented[:1172]
    assert tls.dtls_parse_client_hello(first_datagram) is None
    client_hello = tls.dtls_parse_client_hello(dtls_client_hello_fragmented)
    assert client_hello.sni == "localhost"
