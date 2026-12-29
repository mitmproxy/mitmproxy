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


def test_decode_preserves_newlines_and_binary():
    boundary = "somefancyboundary"
    binary_payload = b"\xff\xd8\xff\r\n\n\r\x00\xff\xd9"
    content = (
        (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="multiline_lf"\r\n\r\n'
            "a\nb\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="multiline_crlf"\r\n\r\n'
            "line1\r\nline2\r\n\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="empty"\r\n\r\n'
            "\r\n"
            f"--{boundary}\r\n"
            "Content-Type: image/jpeg\r\n"
            'Content-Disposition: form-data; name="binary"\r\n\r\n'
        ).encode()
        + binary_payload
        + f"\r\n--{boundary}--\r\n".encode()
    )

    form = multipart.decode_multipart(f"multipart/form-data; {boundary=!s}", content)
    assert form == [
        (b"multiline_lf", b"a\nb"),
        (b"multiline_crlf", b"line1\r\nline2\r\n"),
        (b"empty", b""),
        (b"binary", binary_payload),
    ]


def test_encode_decode_roundtrip():
    ct = "multipart/form-data; boundary=127824672498"
    data = [
        (b"text", b"a\nb\r\nc\n"),
        (b"inline_boundary", b"prefix--127824672498 suffix"),
        (b"binary", b"\xff\xd8\r\n\n\r\x00\xff\xd9"),
        (b"empty", b""),
    ]
    encoded = multipart.encode_multipart(ct, data)
    assert multipart.decode_multipart(ct, encoded) == data


def test_decode_rfc2046_edge_cases():
    boundary = "somefancyboundary"
    content = (
        "preamble text\r\n"
        f"--{boundary}\r\n"
        "\r\n"
        "body without headers\r\n"
        f"--{boundary}\r\n"
        'Content-Type: text/plain; name="wrong.txt"\r\n'
        'content-disposition: form-data; name="right"\r\n\r\n'
        f"inline --{boundary} stays intact\r\n"
        f"--{boundary}--\r\n"
        "epilogue text\r\n"
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="after_close"\r\n\r\n'
        "ignored\r\n"
        f"--{boundary}--\r\n"
    ).encode()

    form = multipart.decode_multipart(f"multipart/form-data; {boundary=!s}", content)
    assert form == [(b"right", f"inline --{boundary} stays intact".encode())]


def test_encode():
    data = [(b"file", b"shell.jpg"), (b"file_size", b"1000")]
    content = multipart.encode_multipart(
        "multipart/form-data; boundary=127824672498", data
    )

    assert b'Content-Disposition: form-data; name="file"' in content
    assert (
        b"Content-Type: text/plain; charset=utf-8\r\n\r\nshell.jpg\r\n--127824672498\r\n"
        in content
    )
    assert b"1000\r\n--127824672498--\r\n" in content
    assert len(content) == 248

    with pytest.raises(ValueError, match=r"boundary found in encoded string"):
        multipart.encode_multipart(
            "multipart/form-data; boundary=127824672498", [(b"key", b"--127824672498")]
        )

    result = multipart.encode_multipart(
        "multipart/form-data; boundary=boundary茅莽", data
    )
    assert result == b""

    assert multipart.encode_multipart("", data) == b""
