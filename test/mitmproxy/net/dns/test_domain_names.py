import re
import struct

import pytest

from mitmproxy.net.dns import domain_names
from mitmproxy.net.dns import types


def test_unpack_from_with_compression():
    assert domain_names.unpack_from_with_compression(
        b"\xff\x03www\x07example\x03org\x00", 1, domain_names.cache()
    ) == (
        "www.example.org",
        17,
    )
    with pytest.raises(
        struct.error, match=re.escape("unpack encountered domain name loop")
    ):
        domain_names.unpack_from_with_compression(
            b"\x03www\xc0\x00", 0, domain_names.cache()
        )
    assert domain_names.unpack_from_with_compression(
        b"\xff\xff\xff\x07example\x03org\x00\xff\xff\xff\x03www\xc0\x03",
        19,
        domain_names.cache(),
    ) == ("www.example.org", 6)


def test_unpack_compression_pointer_to_root():
    buffer = b"\x00\x03www\xc0\x00\xc0\x00"
    cache = domain_names.cache()
    assert domain_names.unpack_from_with_compression(buffer, 1, cache) == ("www", 6)
    assert domain_names.unpack_from_with_compression(buffer, 7, cache) == ("", 2)


def test_unpack_long_pointer_chain():
    """Pointer chains must not be limited by (or run into) Python's recursion limit."""
    name = b"\x07example\x00"
    count = 5000
    pointers = b"".join(
        struct.pack("!H", 0xC000 | (len(name) + 2 * (i - 1) if i else 0))
        for i in range(count)
    )
    buffer = name + pointers
    cache = domain_names.cache()
    last = len(buffer) - 2
    assert domain_names.unpack_from_with_compression(buffer, last, cache) == (
        "example",
        2,
    )
    # all names on the way have been cached.
    assert len(cache) == count + 1
    assert None not in cache.values()

    # same chain, but it ends in a loop.
    buffer = struct.pack("!H", 0xC000 | last) + buffer[2:]
    cache = domain_names.cache()
    for offset in (last, last, 0):
        with pytest.raises(struct.error, match="domain name loop"):
            domain_names.unpack_from_with_compression(buffer, offset, cache)


# 3 * 64 + 62 + 1 = 255 bytes, the maximum permitted by RFC 1035.
MAX_NAME = (b"\x3f" + b"a" * 63) * 3 + b"\x3d" + b"b" * 61 + b"\x00"


def test_max_name_size():
    assert len(MAX_NAME) == 255
    name = domain_names.unpack(MAX_NAME)
    assert domain_names.pack(name) == MAX_NAME
    assert domain_names.unpack_from_with_compression(
        MAX_NAME, 0, domain_names.cache()
    ) == (name, 255)
    # The limit applies to the name, not to its position in the buffer.
    assert domain_names.unpack_from(b"\xff" * 300 + MAX_NAME, 300) == (name, 555)

    too_long = b"\x01c" + MAX_NAME
    err = "domain name longer than 255 bytes"
    with pytest.raises(struct.error, match=err):
        domain_names.unpack(too_long)
    with pytest.raises(struct.error, match=err):
        domain_names.unpack_from_with_compression(too_long, 0, domain_names.cache())


def test_max_name_size_with_compression():
    # skip the first label of MAX_NAME, and then use it as suffix for different names.
    suffix = MAX_NAME[64:]
    fits = b"\x3f" + b"c" * 63 + b"\xc0\x00"
    too_long = b"\x01d\xc0" + bytes([len(suffix)])
    buffer = suffix + fits + too_long
    cache = domain_names.cache()

    with pytest.raises(struct.error, match="domain name longer than 255 bytes"):
        domain_names.unpack_from_with_compression(
            buffer, len(suffix) + len(fits), cache
        )
    # The suffixes are fine on their own.
    name, length = domain_names.unpack_from_with_compression(buffer, len(suffix), cache)
    assert length == len(fits)
    assert len(domain_names.pack(name)) == 255
    assert domain_names.unpack_from_with_compression(buffer, 0, cache) == (
        domain_names.unpack(suffix),
        len(suffix),
    )


def test_max_name_size_idna():
    """The limit applies to the encoded name, which is longer than the decoded one."""
    label = "ü".encode("idna")
    assert label == b"xn--tda"
    encoded = bytes([len(label)]) + label
    assert domain_names.unpack(encoded * 31 + b"\x00") == ".".join("ü" * 31)
    with pytest.raises(struct.error, match="domain name longer than 255 bytes"):
        domain_names.unpack(encoded * 32 + b"\x00")
    with pytest.raises(struct.error, match="domain name longer than 255 bytes"):
        domain_names.unpack_from_with_compression(
            encoded * 16 + b"\x00" + encoded * 16 + b"\xc0\x00",
            129,
            domain_names.cache(),
        )


def test_unpack():
    assert domain_names.unpack(b"\x03www\x07example\x03org\x00") == "www.example.org"
    with pytest.raises(
        struct.error, match=re.escape("unpack requires a buffer of 17 bytes")
    ):
        domain_names.unpack(b"\x03www\x07example\x03org\x00\xff")
    with pytest.raises(
        struct.error,
        match=re.escape("unpack encountered a pointer which is not supported in RDATA"),
    ):
        domain_names.unpack(b"\x03www\x07example\x03org\xc0\x00")
    with pytest.raises(
        struct.error, match=re.escape("unpack requires a label buffer of 10 bytes")
    ):
        domain_names.unpack(b"\x0a")
    with pytest.raises(
        struct.error, match=re.escape("unpack encountered a label of length 64")
    ):
        domain_names.unpack(b"\x40" + (b"a" * 64) + b"\x00")
    with pytest.raises(
        struct.error,
        match=re.escape("unpack encountered an illegal characters at offset 1"),
    ):
        domain_names.unpack(b"\x03\xff\xff\xff\00")


def test_pack():
    assert domain_names.pack("") == b"\x00"
    with pytest.raises(
        ValueError, match=re.escape("domain name 'hello..world' contains empty labels")
    ):
        domain_names.pack("hello..world")
    label = "a" * 64
    name = f"www.{label}.com"
    with pytest.raises(
        ValueError,
        match="label too long",
    ):
        domain_names.pack(name)
    assert domain_names.pack("www.example.org") == b"\x03www\x07example\x03org\x00"


def test_record_data_can_have_compression():
    assert domain_names.record_data_can_have_compression(types.NS)
    assert not domain_names.record_data_can_have_compression(types.HTTPS)


def test_decompress_from_record_data():
    buffer = (
        b"\x10}\x81\x80\x00\x01\x00\x01\x00\x00\x00\x01\x06google\x03com\x00\x00\x06\x00\x01\xc0\x0c\x00\x06\x00"
        + b"\x01\x00\x00\x00\x0c\x00&\x03ns1\xc0\x0c\tdns-admin\xc0\x0c&~gw\x00\x00\x03\x84\x00\x00\x03\x84\x00"
        + b"\x00\x07\x08\x00\x00\x00<\x00\x00)\x02\x00\x00\x00\x00\x00\x00\x00"
    )
    assert (
        domain_names.decompress_from_record_data(buffer, 40, 78, domain_names.cache())
        == b"\x03ns1\x06google\x03com\x00\tdns-admin\x06google\x03com\x00&~gw\x00\x00\x03\x84\x00\x00\x03\x84\x00"
        + b"\x00\x07\x08\x00\x00\x00<"
    )


def test_record_data_contains_fake_pointer():
    # \xd2\a2 and \xc2\x00 seem like domain name compression pointers but are actually part of some other data type
    buffer = (
        b"\xfc\xc7\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00\x06google\x03com\x00\x00\x06\x00\x01\xc0\x0c\x00\x06\x00"
        + b"\x01\x00\x00\x008\x00&\x03ns1\xc0\x0c\tdns-admin\xc0\x0c&\xd2\xa2\xc2\x00\x00\x03\x84\x00\x00\x03\x84\x00"
        + b"\x00\x07\x08\x00\x00\x00<"
    )
    assert (
        domain_names.decompress_from_record_data(buffer, 40, 78, domain_names.cache())
        == b"\x03ns1\x06google\x03com\x00\tdns-admin\x06google\x03com\x00&\xd2\xa2\xc2\x00\x00\x03\x84\x00\x00\x03"
        + b"\x84\x00\x00\x07\x08\x00\x00\x00<"
    )
