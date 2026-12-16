"""
Utility decorators that help build state machines
"""

import functools
from collections.abc import Callable
from typing import Any
from typing import Never
from typing import overload
from typing import Protocol

from mitmproxy.proxy import events


class _ExpectDecorator[E](Protocol):
    def __call__[S, R](
        self, f: Callable[[S, E], R]
    ) -> Callable[[S, events.Event], R]: ...


@overload
def expect() -> _ExpectDecorator[Never]: ...


@overload
def expect[E1: events.Event](e1: type[E1], /) -> _ExpectDecorator[E1]: ...


@overload
def expect[E1: events.Event, E2: events.Event](
    e1: type[E1], e2: type[E2], /
) -> _ExpectDecorator[E1 | E2]: ...


@overload
def expect[E1: events.Event, E2: events.Event, E3: events.Event](
    e1: type[E1], e2: type[E2], e3: type[E3], /
) -> _ExpectDecorator[E1 | E2 | E3]: ...


@overload
def expect[E1: events.Event, E2: events.Event, E3: events.Event, E4: events.Event](
    e1: type[E1], e2: type[E2], e3: type[E3], e4: type[E4], /
) -> _ExpectDecorator[E1 | E2 | E3 | E4]: ...


@overload
def expect(*event_types: type[events.Event]) -> _ExpectDecorator[events.Event]: ...


def expect(*event_types: type[events.Event]) -> _ExpectDecorator[Any]:
    """
    Only allow the given event type.
    If another event is passed, an AssertionError is raised.
    """

    def decorator[S, R](f: Callable[[S, Any], R]) -> Callable[[S, events.Event], R]:
        if __debug__ is True:

            @functools.wraps(f)
            def _check_event_type(self: S, event: events.Event) -> R:
                if isinstance(event, event_types):
                    return f(self, event)
                else:
                    event_types_str = (
                        "|".join(e.__name__ for e in event_types) or "no events"
                    )
                    raise AssertionError(
                        f"Unexpected event type at {f.__qualname__}: "
                        f"Expected {event_types_str}, got {event}."
                    )

            return _check_event_type
        else:  # pragma: no cover
            return f

    return decorator


class ReceiveBuffer:
    """
    A data structure to collect stream contents efficiently in O(n).
    """

    _chunks: list[bytes]
    _len: int

    def __init__(self):
        self._chunks = []
        self._len = 0

    def __iadd__(self, other: bytes):
        assert isinstance(other, bytes)
        self._chunks.append(other)
        self._len += len(other)
        return self

    def __len__(self):
        return self._len

    def __bytes__(self):
        return b"".join(self._chunks)

    def __bool__(self):
        return self._len > 0

    def clear(self):
        self._chunks.clear()
        self._len = 0
