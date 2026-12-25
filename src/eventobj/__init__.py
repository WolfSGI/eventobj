from inspect import Parameter, signature
from uuid import uuid4
from typing import Any, Type
from signature_registries import Registry, Signature, by_order


class Event:

    def __dispatch__(self):
        return ()


class ObjectEvent(Event):

    def __init__(self, obj: Any):
        self.obj = obj

    def __dispatch__(self):
        return (self.obj,)


def signature_of_event(event_type: Type[Event]) -> Signature:
    """The types expected by the constructor of an event."""
    parameters = signature(event_type, eval_str=True).parameters
    return Signature(*[
        Any if parameter.annotation is Parameter.empty
        else parameter.annotation
        for parameter in parameters.values()
        if parameter.kind is not Parameter.KEYWORD_ONLY
    ])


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
        args = event.__dispatch__()
        for handler in self.lookup(event, *args, sorter=by_order):
            if not handler.__evaluate__(event):
                handler(event)
