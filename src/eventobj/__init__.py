from functools import cache
from inspect import signature
from uuid import uuid4
from typing import Any, Type, get_args
from signature_registries import Registry, Signature, by_order


class Event:

    def __dispatch__(self) -> tuple[Any, ...]:
        return ()


class ObjectEvent(Event):

    def __init__(self, obj: Any):
        self.obj = obj

    def __dispatch__(self) -> tuple[Any]:
        return (self.obj,)


@cache
def signature_of_event(event_type: Type[Event]) -> Signature:
    """The types announced by `__dispatch__`."""
    dispatch = signature(event_type.__dispatch__, eval_str=True)
    types = get_args(dispatch.return_annotation)
    if types[-1:] == (...,):
        # `tuple[Any, ...]`, on `Event`: its subclasses choose their values.
        return Signature()
    return Signature(*types)


class Events(Registry):

    def register(self, event_type: Type[Event], *args, name=None, **kwargs):
        expected = signature_of_event(event_type)
        handled = Signature(*args)
        if not handled.is_covered_by(expected):
            raise ValueError(
                'Arguments do not match required event signature')

        if name is None:
            name = str(uuid4())
        return super().register((event_type, *args), name=name, **kwargs)

    def notify(self, event: Event):
        for handler in sorted(self.handlers(event), key=by_order):
            if not handler.__evaluate__(event):
                handler(event)

    def handlers(self, event: Event):
        """Each handler reads the event as the type it is registered for."""
        for registered, handler in self.items():
            event_type = registered.types[0]
            if isinstance(event, event_type):
                values = event_type.__dispatch__(event)
                expected = signature_of_event(event_type)
                if not expected.match(values, None):
                    raise TypeError(
                        f"{event!r} does not give {expected} "
                        f"to the handlers of {event_type.__name__}.")
                if registered.match((event, *values), None):
                    yield handler
