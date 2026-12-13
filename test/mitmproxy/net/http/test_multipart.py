import pytest

from mitmproxy.net.http import multipart


def test_decode():
    boundary = "somefancyboundary"
    content = (
        "--{0}\n"
        'Content-Disposition: form-data; name="field1"\n\n'
        "value1\n"
        "--{0}\n"
        'Content-Disposition: form-data; name="field2"\n\n'
        "value2\n"
        "--{0}--".format(boundary).encode()
    )
    form = multipart.decode_multipart(f"multipart/form-data; {boundary=!s}", content)

    assert len(form) == 2
    assert form[0] == (b"field1", b"value1")
    assert form[1] == (b"field2", b"value2")

    boundary = "boundary茅莽"
    result = multipart.decode_multipart(f"multipart/form-data; {boundary=!s}", content)
    assert result == []

    assert multipart.decode_multipart("", content) == []
    assert multipart.decode_multipart("invalid", content) == []


def test_decode_preserves_newlines_and_binary():
    boundary = "testboundary123"
    binary_payload = b"\xff\xd8\xff\xe0\x00\x0b\x0c\x1c\x1d\x1e\r\n\n\r\r\n\r\nend"
    content = (
        b"preamble\r\n"
        b"--" + boundary.encode() + b"\r\n"
        b'Content-Disposition: form-data; name="text"\r\n\r\n'
        b"a\nb\n\r\n"
        b"--" + boundary.encode() + b"\r\n"
        b"Content-Type: image/jpeg\r\n"
        b'content-disposition: form-data; name="image"; filename="pic.jpg"\r\n\r\n'
        + binary_payload
        + b"\r\n"
        b"--" + boundary.encode() + b"malformed_no_newline"
        b"--" + boundary.encode() + b"\r\n"
        b"Content-Disposition: form-data; name=\"no_sep\"\r\n"
        b"--" + boundary.encode() + b"--\r\n"
        b"epilogue"
    )
    form = multipart.decode_multipart(
        f"multipart/form-data; boundary={boundary}", content
    )
    assert form == [
        (b"text", b"a\nb\n"),
        (b"image", binary_payload),
    ]


def test_encode():
    data = [(b"file", b"shell.jpg"), (b"file_size", b"1000")]
    content = multipart.encode_multipart(
        "multipart/form-data; boundary=127824672498", data
    )

    assert b'Content-Disposition: form-data; name="file"' in content
    assert (
        b"Content-Type: text/plain; charset=utf-8\r\n\r\nshell.jpg\r\n\r\n--127824672498\r\n"
        in content
    )
    assert b"1000\r\n\r\n--127824672498--\r\n" in content
    assert len(content) == 252

    with pytest.raises(ValueError, match=r"boundary found in encoded string"):
        multipart.encode_multipart(
            "multipart/form-data; boundary=127824672498", [(b"key", b"--127824672498")]
        )

    result = multipart.encode_multipart(
        "multipart/form-data; boundary=boundary茅莽", data
    )
    assert result == b""

    assert multipart.encode_multipart("", data) == b""
