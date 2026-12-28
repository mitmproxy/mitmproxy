import struct
from typing import Optional

from . import types

_LABEL_SIZE = struct.Struct("!B")
_POINTER_OFFSET = struct.Struct("!H")
_POINTER_INDICATOR = 0b11000000
_MAX_NAME_SIZE = 255
"""Maximum size of an uncompressed domain name, see RFC 1035, section 2.3.4."""


# offset -> (name, size at this offset, uncompressed size)
Cache = dict[int, Optional[tuple[str, int, int]]]


def cache() -> Cache:
    return dict()


def _unpack_label_into(labels: list[str], buffer: bytes, offset: int) -> int:
    (size,) = _LABEL_SIZE.unpack_from(buffer, offset)
    if size >= 64:
        raise struct.error(f"unpack encountered a label of length {size}")
    elif size == 0:
        return _LABEL_SIZE.size
    else:
        offset += _LABEL_SIZE.size
        end_label = offset + size
        if len(buffer) < end_label:
            raise struct.error(f"unpack requires a label buffer of {size} bytes")
        try:
            labels.append(buffer[offset:end_label].decode("idna"))
        except UnicodeDecodeError:
            raise struct.error(
                f"unpack encountered an illegal characters at offset {offset}"
            )
        return _LABEL_SIZE.size + size


def _check_name_size(size: int) -> None:
    if size > _MAX_NAME_SIZE:
        raise struct.error(
            f"unpack encountered a domain name longer than {_MAX_NAME_SIZE} bytes"
        )


def unpack_from_with_compression(
    buffer: bytes, offset: int, cache: Cache
) -> tuple[str, int]:
    # Pointers can form chains that are longer than Python's recursion limit,
    # so we first follow them to the end and then assemble the names backwards.
    pending: list[tuple[int, list[str], int]] = []
    while offset not in cache:
        cache[offset] = None  # this will indicate that the offset is being unpacked
        labels: list[str] = []
        labels_size = 0
        while True:
            (size,) = _LABEL_SIZE.unpack_from(buffer, offset + labels_size)
            if size & _POINTER_INDICATOR == _POINTER_INDICATOR:
                (pointer,) = _POINTER_OFFSET.unpack_from(buffer, offset + labels_size)
                pending.append((offset, labels, labels_size))
                offset = pointer & ~(_POINTER_INDICATOR << 8)
                break
            else:
                labels_size += _unpack_label_into(labels, buffer, offset + labels_size)
                _check_name_size(labels_size)
                if size == 0:
                    cache[offset] = ".".join(labels), labels_size, labels_size
                    break

    result = cache[offset]
    if result is None:
        raise struct.error(f"unpack encountered domain name loop")
    for offset, labels, labels_size in reversed(pending):
        suffix, _, suffix_size = result
        _check_name_size(labels_size + suffix_size)
        if suffix:  # a pointer may also point to the root domain
            labels.append(suffix)
        result = cache[offset] = (
            ".".join(labels),
            labels_size + _POINTER_OFFSET.size,
            labels_size + suffix_size,
        )
    name, length, _ = result
    return name, length


def unpack_from(buffer: bytes, offset: int) -> tuple[str, int]:
    """Converts RDATA into a domain name without pointer compression from a given offset and also returns the binary size."""
    labels: list[str] = []
    start_offset = offset
    while True:
        (size,) = _LABEL_SIZE.unpack_from(buffer, offset)
        if size & _POINTER_INDICATOR == _POINTER_INDICATOR:
            raise struct.error(
                f"unpack encountered a pointer which is not supported in RDATA"
            )
        else:
            offset += _unpack_label_into(labels, buffer, offset)
            _check_name_size(offset - start_offset)
            if size == 0:
                break
    return ".".join(labels), offset


def unpack(buffer: bytes) -> str:
    """Converts RDATA into a domain name without pointer compression."""
    name, length = unpack_from(buffer, 0)
    if length != len(buffer):
        raise struct.error(f"unpack requires a buffer of {length} bytes")
    return name


def pack(name: str) -> bytes:
    """Converts a domain name into RDATA without pointer compression."""
    buffer = bytearray()
    if len(name) > 0:
        for part in name.split("."):
            label = part.encode("idna")
            size = len(label)
            if size == 0:
                raise ValueError(f"domain name '{name}' contains empty labels")
            if size >= 64:  # pragma: no cover
                # encoding with 'idna' will already have raised an exception earlier
                raise ValueError(
                    f"encoded label '{part}' of domain name '{name}' is too long ({size} bytes)"
                )
            buffer.extend(_LABEL_SIZE.pack(size))
            buffer.extend(label)
    buffer.extend(_LABEL_SIZE.pack(0))
    return bytes(buffer)


def record_data_can_have_compression(record_type: int) -> bool:
    if record_type in (
        types.CNAME,
        types.HINFO,
        types.MB,
        types.MD,
        types.MF,
        types.MG,
        types.MINFO,
        types.MR,
        types.MX,
        types.NS,
        types.PTR,
        types.SOA,
        types.TXT,
        types.RP,
        types.AFSDB,
        types.RT,
        types.SIG,
        types.PX,
        types.NXT,
        types.NAPTR,
        types.SRV,
    ):
        return True
    return False


def decompress_from_record_data(
    buffer: bytes, offset: int, end_data: int, cached_names: Cache
) -> bytes:
    # we decompress compression pointers in RDATA by iterating through each byte and checking
    # if it has a leading 0b11, if so we try to decompress it and update it in the data variable.
    data = bytearray(buffer[offset:end_data])
    data_offset = 0
    decompress_size = 0
    while data_offset < end_data - offset:
        if buffer[offset + data_offset] & _POINTER_INDICATOR == _POINTER_INDICATOR:
            try:
                (
                    rr_name,
                    rr_name_len,
                ) = unpack_from_with_compression(
                    buffer, offset + data_offset, cached_names
                )
                data[
                    data_offset + decompress_size : data_offset
                    + decompress_size
                    + rr_name_len
                ] = pack(rr_name)
                decompress_size += len(rr_name)
                data_offset += rr_name_len
                continue
            except struct.error:
                # the byte isn't actually a domain name compression pointer but some other data type
                pass
        data_offset += 1
    return bytes(data)
