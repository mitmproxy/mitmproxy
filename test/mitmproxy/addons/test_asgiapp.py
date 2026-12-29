import asyncio
import json

import flask
import pytest
from flask import request

from mitmproxy.addons import asgiapp
from mitmproxy.addons import next_layer
from mitmproxy.addons.proxyserver import Proxyserver
from mitmproxy.test import taddons
from mitmproxy.test import tflow

tapp = flask.Flask(__name__)


@tapp.route("/")
def hello():
    return "testapp"


@tapp.route("/parameters")
def request_check():
    args = {}
    for k in request.args.keys():
        args[k] = request.args[k]
    return json.dumps(args)


@tapp.route("/requestbody", methods=["POST"])
def request_body():
    return json.dumps({"body": request.data.decode()})


@tapp.route("/error")
def error():
    raise ValueError("An exception...")


async def errapp(scope, receive, send):
    raise ValueError("errapp")


async def noresponseapp(scope, receive, send):
    return


@pytest.mark.parametrize(
    "target,expected_path,expected_raw_path,expected_query",
    [
        (
            "/user/J%C3%BCrgen?x=1&y=a%20b",
            "/user/Jürgen",
            b"/user/J%C3%BCrgen",
            b"x=1&y=a%20b",
        ),
        ("/user/hello%20world", "/user/hello world", b"/user/hello%20world", b""),
        (
            "/user/me@example.org/a+b",
            "/user/me@example.org/a+b",
            b"/user/me@example.org/a+b",
            b"",
        ),
        ("/a%3Fb?q=1", "/a?b", b"/a%3Fb", b"q=1"),
        ("/caf%C3%A9/plain", "/café/plain", b"/caf%C3%A9/plain", b""),
    ],
)
def test_make_scope_path(target, expected_path, expected_raw_path, expected_query):
    flow = tflow.tflow(req=None)
    flow.request.path = target
    with taddons.context():
        scope = asgiapp.make_scope(flow)
    assert scope["path"] == expected_path
    assert scope["raw_path"] == expected_raw_path
    assert scope["query_string"] == expected_query


@pytest.mark.parametrize(
    "target,expected",
    [
        ("/user/J%C3%BCrgen", "Jürgen"),
        ("/user/hello%20world", "hello world"),
        ("/user/me@example.org", "me@example.org"),
        ("/user/a+b", "a+b"),
    ],
)
def test_wsgi_app_receives_decoded_path(target, expected):
    app = flask.Flask(__name__)

    @app.route("/user/<name>")
    def user(name):
        return name

    flow = tflow.tflow(req=None)
    flow.request.method = "GET"
    flow.request.path = target
    addon = asgiapp.WSGIApp(app, "example.com", 80)
    with taddons.context():
        asyncio.run(asgiapp.serve(addon.asgi_app, flow))
    assert flow.response.status_code == 200
    assert flow.response.get_text() == expected


async def test_asgi_full(caplog):
    ps = Proxyserver()
    addons = [
        asgiapp.WSGIApp(tapp, "testapp", 80),
        asgiapp.ASGIApp(errapp, "errapp", 80),
        asgiapp.ASGIApp(noresponseapp, "noresponseapp", 80),
    ]
    with taddons.context(ps, *addons) as tctx:
        tctx.master.addons.add(next_layer.NextLayer())
        tctx.configure(ps, listen_host="127.0.0.1", listen_port=0)
        assert await ps.setup_servers()
        proxy_addr = ("127.0.0.1", ps.listen_addrs()[0][1])

        # We parallelize connection establishment/closure because those operations tend to be slow.
        [
            (r1, w1),
            (r2, w2),
            (r3, w3),
            (r4, w4),
            (r5, w5),
        ] = await asyncio.gather(
            asyncio.open_connection(*proxy_addr),
            asyncio.open_connection(*proxy_addr),
            asyncio.open_connection(*proxy_addr),
            asyncio.open_connection(*proxy_addr),
            asyncio.open_connection(*proxy_addr),
        )

        req = f"GET http://testapp:80/ HTTP/1.1\r\n\r\n"
        w1.write(req.encode())
        header = await r1.readuntil(b"\r\n\r\n")
        assert header.startswith(b"HTTP/1.1 200 OK")
        body = await r1.readuntil(b"testapp")
        assert body == b"testapp"

        req = f"GET http://testapp:80/parameters?param1=1&param2=2 HTTP/1.1\r\n\r\n"
        w2.write(req.encode())
        header = await r2.readuntil(b"\r\n\r\n")
        assert header.startswith(b"HTTP/1.1 200 OK")
        body = await r2.readuntil(b"}")
        assert body == b'{"param1": "1", "param2": "2"}'

        req = f"POST http://testapp:80/requestbody HTTP/1.1\r\nContent-Length: 6\r\n\r\nHello!"
        w3.write(req.encode())
        header = await r3.readuntil(b"\r\n\r\n")
        assert header.startswith(b"HTTP/1.1 200 OK")
        body = await r3.readuntil(b"}")
        assert body == b'{"body": "Hello!"}'

        req = f"GET http://errapp:80/?foo=bar HTTP/1.1\r\n\r\n"
        w4.write(req.encode())
        header = await r4.readuntil(b"\r\n\r\n")
        assert header.startswith(b"HTTP/1.1 500")
        body = await r4.readuntil(b"ASGI Error")
        assert body == b"ASGI Error"
        assert "ValueError" in caplog.text

        req = f"GET http://noresponseapp:80/ HTTP/1.1\r\n\r\n"
        w5.write(req.encode())
        header = await r5.readuntil(b"\r\n\r\n")
        assert header.startswith(b"HTTP/1.1 500")
        body = await r5.readuntil(b"ASGI Error")
        assert body == b"ASGI Error"
        assert "no response sent" in caplog.text

        w1.close()
        w2.close()
        w3.close()
        w4.close()
        w5.close()
        await asyncio.gather(
            w1.wait_closed(),
            w2.wait_closed(),
            w3.wait_closed(),
            w4.wait_closed(),
            w5.wait_closed(),
        )

        tctx.configure(ps, server=False)
        assert await ps.setup_servers()
