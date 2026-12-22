from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from OpenSSL import crypto

from mitmproxy.addons import boringfail_cert


def _tlv(tag: int, content: bytes) -> bytes:
    assert len(content) < 0x80
    return bytes([tag, len(content)]) + content


def _cert_with_validity(
    times: bytes,
    *,
    version: bool = False,
    validity_tag: int = 0x30,
) -> bytes:
    filler = _tlv(0x02, b"\x01")
    kids = []
    if version:
        kids.append(_tlv(0xA0, _tlv(0x02, b"\x02")))
    kids.extend([filler, filler, filler])
    kids.append(_tlv(validity_tag, times))
    return _tlv(0x30, _tlv(0x30, b"".join(kids)))


def test_normalize_host():
    assert boringfail_cert.normalize_host(None) == ""
    assert boringfail_cert.normalize_host("") == ""
    assert boringfail_cert.normalize_host("  Example.COM.  ") == "example.com"


def test_cache_name():
    assert boringfail_cert.cache_name("Example.COM.") == boringfail_cert.cache_name(
        "example.com"
    )


def test_der_to_pem():
    pem = boringfail_cert.der_to_pem(b"a" * 60)
    assert pem.startswith("-----BEGIN CERTIFICATE-----\n")
    assert pem.endswith("\n-----END CERTIFICATE-----\n")
    assert len(pem.splitlines()) == 4


def test_corrupt_validity_times():
    utc = _tlv(0x17, b"240101000000Z")
    general = _tlv(0x18, b"20250101000000Z")
    original = _cert_with_validity(utc + general)
    corrupted = boringfail_cert.corrupt_validity_times(original)
    assert corrupted != original
    assert b"X" * 13 in corrupted
    assert b"X" * 15 in corrupted

    versioned = _cert_with_validity(utc + general, version=True)
    assert boringfail_cert.corrupt_validity_times(versioned) != versioned


@pytest.mark.parametrize(
    ("der", "message"),
    [
        (b"\x30", "truncated DER TLV"),
        (b"\x30\x80", "unsupported DER length"),
        (b"\x30\x85\x00\x00\x00\x00\x00", "unsupported DER length"),
        (b"\x30\x05\x00", "DER TLV exceeds buffer"),
        (b"\x31\x00", "certificate is not a DER SEQUENCE"),
        (_tlv(0x30, b""), "missing TBSCertificate"),
        (_tlv(0x30, _tlv(0x31, b"")), "missing TBSCertificate"),
        (b"\x30\x03\x30\x02\x00\x00", "DER children do not align with parent length"),
        (_tlv(0x30, _tlv(0x30, _tlv(0x02, b"\x01") * 3)), "no validity field"),
        (
            _tlv(0x30, _tlv(0x30, _tlv(0x02, b"\x01") * 3 + _tlv(0x05, b""))),
            "validity is not a SEQUENCE",
        ),
        (
            _cert_with_validity(_tlv(0x17, b"240101000000Z")),
            "fewer than two times",
        ),
        (
            _cert_with_validity(_tlv(0x04, b"2024") + _tlv(0x04, b"2025")),
            "unexpected time tag",
        ),
        (
            _cert_with_validity(_tlv(0x17, b"") + _tlv(0x17, b"240101000000Z")),
            "zero-length time",
        ),
    ],
)
def test_corrupt_validity_times_invalid(der, message):
    with pytest.raises(ValueError, match=message):
        boringfail_cert.corrupt_validity_times(der)


def test_generate_attacker_key():
    key = boringfail_cert.generate_attacker_key()
    assert isinstance(key, ec.EllipticCurvePrivateKey)
    assert key.curve.name == "secp256r1"


def test_build_malformed_leaf():
    key = boringfail_cert.generate_attacker_key()
    with pytest.raises(ValueError, match="empty host name"):
        boringfail_cert.build_malformed_leaf("  ", key)

    for host in ("Example.COM.", "192.0.2.42", "2001:db8::1"):
        der = boringfail_cert.build_malformed_leaf(host, key)
        assert der.startswith(b"\x30")
        assert b"X" * 13 in der


def test_fetch_genuine_chain(tdata, monkeypatch):
    cert_pem = Path(
        tdata.path("mitmproxy/net/data/verificationcerts/trusted-leaf.crt")
    ).read_bytes()
    cert = crypto.load_certificate(crypto.FILETYPE_PEM, cert_pem)
    expected = crypto.dump_certificate(crypto.FILETYPE_PEM, cert).decode("ascii")

    instances = []

    class FakeConnection:
        chain = [cert]

        def __init__(self, ctx, sock):
            self.ctx = ctx
            self.sock = sock
            self.closed = False
            self.sni = None
            self.blocking = None
            self.connect_state = False
            self.handshake = False
            instances.append(self)

        def setblocking(self, flag):
            self.blocking = flag

        def set_tlsext_host_name(self, name):
            self.sni = name

        def set_connect_state(self):
            self.connect_state = True

        def do_handshake(self):
            self.handshake = True

        def get_peer_cert_chain(self):
            return self.chain

        def close(self):
            self.closed = True

    connections = []

    def fake_create_connection(address, timeout):
        connections.append((address, timeout))
        return object()

    monkeypatch.setattr(
        boringfail_cert.socket, "create_connection", fake_create_connection
    )
    monkeypatch.setattr(boringfail_cert.SSL, "Connection", FakeConnection)

    result = boringfail_cert.fetch_genuine_chain(" Example.COM. ", port=8443, timeout=3)
    assert result == expected
    assert connections == [(("example.com", 8443), 3)]
    conn = instances[-1]
    assert conn.blocking == 1
    assert conn.sni == b"example.com"
    assert conn.connect_state
    assert conn.handshake
    assert conn.closed

    result = boringfail_cert.fetch_genuine_chain("192.0.2.42", timeout=1)
    assert result == expected
    conn = instances[-1]
    assert conn.sni is None
    assert conn.closed


def test_fetch_genuine_chain_errors(monkeypatch):
    class NoChainConnection:
        def __init__(self, ctx, sock):
            self.closed = False

        def setblocking(self, flag):
            pass

        def set_tlsext_host_name(self, name):
            pass

        def set_connect_state(self):
            pass

        def do_handshake(self):
            pass

        def get_peer_cert_chain(self):
            return None

        def close(self):
            self.closed = True

    def fake_create_connection(address, timeout):
        return object()

    monkeypatch.setattr(
        boringfail_cert.socket, "create_connection", fake_create_connection
    )
    monkeypatch.setattr(boringfail_cert.SSL, "Connection", NoChainConnection)

    with pytest.raises(
        RuntimeError, match="no certificate chain returned by example.com"
    ):
        boringfail_cert.fetch_genuine_chain("example.com")

    def fail_connection(address, timeout):
        raise OSError("connection refused")

    monkeypatch.setattr(boringfail_cert.socket, "create_connection", fail_connection)
    with pytest.raises(RuntimeError, match="could not fetch certificate chain"):
        boringfail_cert.fetch_genuine_chain("example.com")

    class FailingConnection(NoChainConnection):
        def do_handshake(self):
            raise OSError("handshake failed")

    monkeypatch.setattr(
        boringfail_cert.socket, "create_connection", fake_create_connection
    )
    monkeypatch.setattr(boringfail_cert.SSL, "Connection", FailingConnection)
    with pytest.raises(RuntimeError, match="could not fetch certificate chain"):
        boringfail_cert.fetch_genuine_chain("example.com")


def test_build_chain_file(tmp_path, monkeypatch):
    key = boringfail_cert.generate_attacker_key()
    with pytest.raises(ValueError, match="empty host name"):
        boringfail_cert.build_chain_file(" ", key, tmp_path)

    chain_file = boringfail_cert.build_chain_file(
        " Example.COM. ",
        key,
        tmp_path / "cache",
        genuine_chain=b"GENUINE\n",
        port=8443,
    )
    assert chain_file == (
        tmp_path / "cache" / f"{boringfail_cert.cache_name('example.com')}-8443.pem"
    )
    data = chain_file.read_bytes()
    assert data.startswith(b"-----BEGIN CERTIFICATE-----\n")
    assert data.endswith(b"GENUINE\n")

    calls = []

    def fake_fetch(host, *, port=443, timeout=20):
        calls.append((host, port, timeout))
        return "FETCHED\n"

    monkeypatch.setattr(boringfail_cert, "fetch_genuine_chain", fake_fetch)
    chain_file = boringfail_cert.build_chain_file(
        "example.com", key, tmp_path, port=4443, timeout=5
    )
    assert calls == [("example.com", 4443, 5)]
    assert chain_file.name == f"{boringfail_cert.cache_name('example.com')}-4443.pem"
    assert chain_file.read_bytes().endswith(b"FETCHED\n")
