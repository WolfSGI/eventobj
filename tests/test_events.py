from typing import Any
import pytest
from unittest.mock import Mock, call
from eventobj import Event, ObjectEvent, Events
from prejudice.errors import ConstraintError


def test_basic_usecase():
    events = Events()
    mock = Mock()
    assert len(events) == 0

    @events.register(Event)
    def very_simple_handler(event):
        mock.touch(event)

    assert len(events) == 1

    event = Event()
    events.notify(event)
    mock.touch.assert_called_with(event)


def test_basic_usecase_naming_conflict():
    events = Events()
    mock = Mock()
    assert len(events) == 0

    @events.register(Event, name="test")
    def very_simple_handler(event):
        mock.touch(event)

    with pytest.raises(ValueError):
        @events.register(Event, name="test")
        def other_simple_handler(event):
            mock.touch(event)


def test_sorted_events():

    events = Events()
    mock = Mock()

    @events.register(Event, order=3)
    def handler1(event):
        mock.touch('handler1')


    @events.register(Event, order=1)
    def handler2(event):
        mock.touch('handler2')


    @events.register(Event, order=2)
    def handler3(event):
        mock.touch('handler3')


    assert len(events) == 3
    event = Event()
    events.notify(event)

    mock.touch.assert_has_calls(
        (call("handler2"), call("handler3"), call("handler1"))
    )


def test_basic_inheritence():
    events = Events()
    mock = Mock()


    class SomeEvent(Event):
        ...


    @events.register(Event)
    def very_simple_handler(event):
        mock.touch(event)


    event = SomeEvent()
    events.notify(event)

    mock.touch.assert_called_with(event)


def test_object_event():

    events = Events()
    mock = Mock()


    @events.register(ObjectEvent, object)
    def handler_for_all(event):
        mock.touch(f'generic {event.obj}')


    @events.register(ObjectEvent, str)
    def handler2_for_str(event):
        mock.touch(f'str {event.obj}')


    @events.register(ObjectEvent, int)
    def handler3_for_int(event):
        mock.touch(f'int {event.obj}')


    event = ObjectEvent("42")
    events.notify(event)

    mock.touch.assert_has_calls(
        (call("generic 42"), call("str 42")), any_order=True
    )
    mock.reset()

    event = ObjectEvent(42)
    events.notify(event)

    mock.touch.assert_has_calls((call("int 42"),))


def test_event_typing():

    events = Events()
    mock = Mock()


    class SomeEvent(ObjectEvent):

        def __init__(self, obj: str):
            """Works only for str.
            """
            self.obj = obj

        def __dispatch__(self) -> tuple[str]:
            return (self.obj,)


    @events.register(SomeEvent, str)
    def handler2_for_str(event):
        mock.touch(f'str {event.obj}')


    with pytest.raises(ValueError):
        @events.register(SomeEvent, int)
        def handler3_for_int(event):
            mock.touch(f'int {event.obj}')


def test_events_merging():

    events1 = Events()
    events2 = Events()

    @events1.register(ObjectEvent, str)
    def handler_for_str(event):
        mock.touch(f'str {event.obj}')


    @events1.register(ObjectEvent, int)
    def handler_for_int(event):
        mock.touch(f'int {event.obj}')


    @events2.register(ObjectEvent, str)
    def other_handler_for_str(event):
        mock.touch(f'other str {event.obj}')


    @events2.register(ObjectEvent, int)
    def other_handler_for_int(event):
        mock.touch(f'other int {event.obj}')


    assert len(events1) == 2
    assert len(events2) == 2

    events = events1 | events2
    assert len(events) == 4

    mock = Mock()
    event = ObjectEvent("42")
    events.notify(event)
    mock.touch.assert_has_calls(
        (call("str 42"), call("other str 42")), any_order=True
    )

    mock.reset()
    event = ObjectEvent(42)
    events.notify(event)
    mock.touch.assert_has_calls(
        (call("int 42"), call("other int 42")), any_order=True
    )


def test_events_merging_naming_squash():

    events1 = Events()
    events2 = Events()

    @events1.register(ObjectEvent, str, name="test")
    def handler_for_str(event):
        mock.touch(f'str {event.obj}')


    @events2.register(ObjectEvent, str, name="test")
    def other_handler_for_str(event):
        mock.touch(f'other str {event.obj}')


    events = events1 | events2
    mock = Mock()
    event = ObjectEvent("42")
    events.notify(event)
    mock.touch.assert_has_calls(
        (call("other str 42"),), any_order=True
    )


def test_complex_event_dispatch():

    mock = Mock()

    class MyEvent(Event):

        def __init__(self, val1: str, val2: int, val3):
            self.val1 = val1
            self.val2 = val2
            self.val3 = val3

        def __dispatch__(self) -> tuple[str, int, Any]:
            return (self.val1, self.val2, self.val3)


    events = Events()
    @events.register(MyEvent, str, int, bool)
    def handler_for_str_int_bool(event):
        mock.touch(f'got {event.val1, event.val2, event.val3}')


    @events.register(MyEvent, str, int, str)
    def handler_for_other(event):
        mock.touch(f'other got {event.val1, event.val2, event.val3}')


    event = MyEvent("abc", 42, False)
    events.notify(event)
    mock.touch.assert_has_calls(
        (call("got ('abc', 42, False)"),), any_order=True
    )


def test_object_event_generic_types():

    class ListEvent(ObjectEvent):

        def __init__(self, obj: list[str] | list[int]):
            self.obj = obj

        def __dispatch__(self) -> tuple[list[str] | list[int]]:
            return (self.obj,)

    events = Events()
    mock = Mock()

    @events.register(ListEvent, list[str])
    def handler_for_strings(event):
        mock.touch('strings')

    @events.register(ListEvent, list[int])
    def handler_for_integers(event):
        mock.touch('integers')

    events.notify(ListEvent(["a", "b"]))
    assert mock.touch.mock_calls == [call("strings")]

    mock.reset_mock()
    events.notify(ListEvent([1, 2]))
    assert mock.touch.mock_calls == [call("integers")]

    with pytest.raises(ValueError):
        events.register(ListEvent, list[bytes])(handler_for_strings)


def is_published(event):
    if event.obj != "published":
        raise ConstraintError("Not published.")


def test_notify_conditions():
    events = Events()
    mock = Mock()

    @events.register(ObjectEvent, str, conditions=(is_published,))
    def handler_for_published(event):
        mock.touch(event.obj)

    events.notify(ObjectEvent("draft"))
    mock.touch.assert_not_called()

    events.notify(ObjectEvent("published"))
    mock.touch.assert_called_once_with("published")


def test_notify_conditions_only_skip_their_handler():
    events = Events()
    mock = Mock()

    @events.register(ObjectEvent, str, order=1, conditions=(is_published,))
    def handler_for_published(event):
        mock.touch("published only")

    @events.register(ObjectEvent, str, order=2)
    def handler_for_all(event):
        mock.touch("all")

    events.notify(ObjectEvent("draft"))
    assert mock.touch.mock_calls == [call("all")]

    mock.reset_mock()
    events.notify(ObjectEvent("published"))
    assert mock.touch.mock_calls == [call("published only"), call("all")]


def test_notify_conditions_must_all_pass():

    def refuse(event):
        raise ConstraintError("Refused.")

    events = Events()
    mock = Mock()
    events.register(
        ObjectEvent, str, conditions=(is_published, refuse))(mock.touch)
    events.notify(ObjectEvent("published"))
    mock.touch.assert_not_called()


def test_notify_conditions_errors_are_not_hidden():

    def broken(event):
        raise KeyError("A bug.")

    events = Events()
    events.register(ObjectEvent, str, conditions=(broken,))(Mock())
    with pytest.raises(KeyError):
        events.notify(ObjectEvent("published"))


def test_event_with_several_arguments():
    """Each argument has to be accepted by the event."""

    class Page: ...
    class HomePage(Page): ...

    class Moved(Event):

        def __init__(self, obj: Page, position: int):
            self.obj = obj
            self.position = position

        def __dispatch__(self) -> tuple[Page, int]:
            return self.obj, self.position

    events = Events()
    called = []

    @events.register(Moved, HomePage, int)
    def home_moved(event):
        called.append(event.position)

    # More specific for the first argument, but wrong for the second.
    with pytest.raises(ValueError):
        events.register(Moved, HomePage, str)(home_moved)

    events.notify(Moved(HomePage(), 1))
    events.notify(Moved(Page(), 2))
    assert called == [1]


def test_handler_for_every_event():
    events = Events()
    called = []
    events.register(ObjectEvent, str, order=2)(lambda e: called.append("str"))
    events.register(Event, order=1)(lambda e: called.append("all"))
    events.notify(ObjectEvent("a"))
    assert called == ["all", "str"]
    events.notify(ObjectEvent(1))
    events.notify(Event())
    assert called == ["all", "str", "all", "all"]


def test_types_come_from_dispatch():

    class Edited(ObjectEvent):

        def __init__(self, obj: str, user: int):
            self.obj = obj
            self.user = user

        def __dispatch__(self) -> tuple[str]:
            return (self.obj,)

    events = Events()
    called = []
    events.register(Edited, str)(called.append)
    with pytest.raises(ValueError):
        events.register(Edited, str, int)(called.append)
    events.notify(Edited("a", 1))
    assert len(called) == 1


class User: ...


class UserEvent(Event):

    def __init__(self, user: User):
        self.user = user

    def __dispatch__(self) -> tuple[User]:
        return (self.user,)


def test_handlers_read_the_event_as_their_own_type():

    class UserAction(UserEvent):

        def __init__(self, user: User, obj: Any):
            self.user = user
            self.obj = obj

        def __dispatch__(self) -> tuple[User, Any]:  # type: ignore[override]
            return self.user, self.obj

    events = Events()
    called = []
    events.register(UserEvent, User)(lambda e: called.append("user"))
    events.register(UserAction, User, str)(lambda e: called.append("str"))
    events.register(UserAction, User, int)(lambda e: called.append("int"))
    events.notify(UserAction(User(), "a"))
    assert called == ["user", "str"]


def test_event_not_giving_what_its_type_announces():

    class Wrong(UserEvent):

        def __init__(self, user: str):
            self.user = user

    events = Events()
    events.register(UserEvent, User)(Mock())
    with pytest.raises(TypeError, match="UserEvent"):
        events.notify(Wrong("bob"))
