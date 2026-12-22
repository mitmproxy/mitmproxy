from io import BytesIO

import pytest

from mitmproxy import exceptions
from mitmproxy import io
from mitmproxy.flow import Error
from mitmproxy.io import tnetstring
from mitmproxy.test import tflow


@pytest.mark.parametrize(
    "dumpfile, url, count",
    [
        ["dumpfile-011.mitm", "https://example.com/", 1],
        ["dumpfile-018.mitm", "https://www.example.com/", 1],
        ["dumpfile-019.mitm", "https://webrv.rtb-seller.com/", 1],
        ["dumpfile-7-websocket.mitm", "https://echo.websocket.org/", 6],
        ["dumpfile-7.mitm", "https://example.com/", 2],
        ["dumpfile-10.mitm", "https://example.com/", 1],
        ["dumpfile-19.mitm", "https://cloudflare-quic.com/", 1],
    ],
)
def test_load(tdata, dumpfile, url, count):
    with open(tdata.path("mitmproxy/data/" + dumpfile), "rb") as f:
        flow_reader = io.FlowReader(f)
        flows = list(flow_reader.stream())
        assert len(flows) == count
        assert flows[-1].request.url.startswith(url)


@pytest.mark.parametrize(
    "msg,code",
    [
        (Error.KILLED_MESSAGE, Error.Code.KILLED),
        ("server closed connection", Error.Code.GENERIC),
    ],
)
def test_error_code(msg, code):
    """Flow format version 21 did not have an error code."""
    state = tflow.tflow(err=Error(msg)).get_state()
    state["version"] = 21
    del state["error"]["code"]

    (f,) = io.FlowReader(BytesIO(tnetstring.dumps(state))).stream()
    assert f.error.msg == msg
    assert f.error.code is code


def test_cannot_convert(tdata):
    with open(tdata.path("mitmproxy/data/dumpfile-010.mitm"), "rb") as f:
        flow_reader = io.FlowReader(f)
        with pytest.raises(exceptions.FlowReadException):
            list(flow_reader.stream())
