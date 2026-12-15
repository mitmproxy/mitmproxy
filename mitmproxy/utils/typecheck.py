import typing
from collections import abc

try:
    from types import UnionType
except ImportError:  # pragma: no cover
    UnionType = object()  # type: ignore

Type = typing.Union[
    typing.Any  # anything more elaborate really fails with mypy at the moment.
]


def _check_option_type(name: str, value: typing.Any, typeinfo: Type) -> str | None:
    """
    Return an error message if value is not an instance of typeinfo, or None.
    Returning a string instead of raising recursively avoids traceback
    allocations on Union checks and exception <-> traceback reference cycles.
    """
    origin = typing.get_origin(typeinfo)

    if origin is typing.Union or origin is UnionType:
        for T in typing.get_args(typeinfo):
            if _check_option_type(name, value, T) is None:
                return None
    elif origin is tuple:
        types = typing.get_args(typeinfo)
        if isinstance(value, (tuple, list)) and len(types) == len(value):
            for i, (x, T) in enumerate(zip(value, types)):
                if (err_msg := _check_option_type(f"{name}[{i}]", x, T)) is not None:
                    return err_msg
            return None
    elif origin is abc.Sequence:
        T = typing.get_args(typeinfo)[0]
        if isinstance(value, (tuple, list)):
            for v in value:
                if (err_msg := _check_option_type(name, v, T)) is not None:
                    return err_msg
            return None
    elif origin is typing.IO or typeinfo in (typing.TextIO, typing.BinaryIO):
        if hasattr(value, "read"):
            return None
    elif typeinfo is typing.Any:
        return None
    else:
        if isinstance(value, typeinfo):
            return None
        if typeinfo is float and isinstance(value, int):
            return None

    return f"Expected {typeinfo} for {name}, but got {type(value)}."


def check_option_type(name: str, value: typing.Any, typeinfo: Type) -> None:
    """
    Check if the provided value is an instance of typeinfo and raises a
    TypeError otherwise. This function supports only those types required for
    options.
    """
    if (err_msg := _check_option_type(name, value, typeinfo)) is not None:
        raise TypeError(err_msg)


def typespec_to_str(typespec: typing.Any) -> str:
    if typespec in (str, int, float, bool):
        t = typespec.__name__
    elif typespec == typing.Optional[str]:
        t = "optional str"
    elif typespec in (typing.Sequence[str], abc.Sequence[str]):
        t = "sequence of str"
    elif typespec == typing.Optional[int]:
        t = "optional int"
    else:
        raise NotImplementedError
    return t
