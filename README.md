# eventobj

Create events, and handle them by their **type** and by the types of the
**values** they carry.


## Usage

`ObjectEvent` carries an object. A handler is registered for the type of the
event, then for the type of the object:

```python
from typing import Any
from eventobj import Event, Events, ObjectEvent


class Document:

    def __init__(self, title):
        self.title = title


class ObjectAdded(ObjectEvent):
    pass


events = Events()
journal = []


@events.register(ObjectAdded, Document)
def document_added(event):
    journal.append(f"New document: {event.obj.title}")


events.notify(ObjectAdded(Document("Report")))
events.notify(ObjectAdded("not a document"))
assert journal == ["New document: Report"]
```

Subclasses are handled too: a handler for `ObjectEvent` also receives an
`ObjectAdded`. Use `Any` to accept every object, and `Event` alone to receive
every event:

```python
@events.register(ObjectEvent, Any, order=1)
def any_object(event):
    journal.append("any object")


@events.register(Event, order=2)
def any_event(event):
    journal.append("any event")


journal.clear()
events.notify(ObjectAdded(Document("Report")))
assert journal == ["New document: Report", "any object", "any event"]
```

All the handlers that match are called, by `order`. It is 0 by default, and
equal ones are called in the order of registration.

## Your own events

An event gives its values with `__dispatch__`. The return annotation is
required as soon as there are values: it tells which types a handler can be
registered for.

```python
class User:

    def __init__(self, name):
        self.name = name


class UserEvent(Event):

    def __init__(self, user: User):
        self.user = user

    def __dispatch__(self) -> tuple[User]:
        return (self.user,)


class UserAction(UserEvent):

    def __init__(self, user: User, obj: Any):
        self.user = user
        self.obj = obj

    def __dispatch__(self) -> tuple[User, Any]:  # type: ignore[override]
        return self.user, self.obj


events = Events()
journal = []


@events.register(UserEvent, User)
def user_seen(event):
    journal.append(f"{event.user.name} was seen")


@events.register(UserAction, User, Document)
def document_used(event):
    journal.append(f"{event.user.name} used {event.obj.title}")


events.notify(UserAction(User("Ana"), Document("Report")))
assert journal == ["Ana was seen", "Ana used Report"]
```

Each handler reads the event with the `__dispatch__` of the type it is
registered for. This is why `user_seen` is called, although a `UserAction` gives
one more value. In return, a subclass has to keep the attributes that the
`__dispatch__` of its parent reads.

The `# type: ignore[override]` is for mypy, which doesn't accept a subclass with
more values than its parent.

Mistakes are not silent:

- `register` raises a `ValueError` if the types of a handler don't match those of
  the event.
- `notify` raises a `TypeError` if an event doesn't give the values announced by
  the type of a handler.

## Conditions

A handler can have conditions, made with
[prejudice](https://pypi.org/project/prejudice/). It is skipped if one of them
raises a `ConstraintError`, and the other handlers are still called:

```python
from prejudice.errors import ConstraintError


def has_title(event):
    if not event.obj.title:
        raise ConstraintError("No title.")


events = Events()
journal = []


@events.register(ObjectAdded, Document, conditions=(has_title,))
def index_title(event):
    journal.append(event.obj.title)


events.notify(ObjectAdded(Document("")))
events.notify(ObjectAdded(Document("Report")))
assert journal == ["Report"]
```

## Merging

Like any registry of
[signature_registries](https://pypi.org/project/signature_registries/), `Events`
are merged with `|` and `|=`. An application can gather the handlers of its
plugins:

```python
plugin = Events()


@plugin.register(ObjectAdded, Document)
def notify_by_mail(event):
    journal.append("mail sent")


journal.clear()
application = events | plugin
application.notify(ObjectAdded(Document("Report")))
assert journal == ["Report", "mail sent"]
```
