from contextlib import contextmanager
from contextvars import ContextVar

current_request = ContextVar("audit_current_request", default=None)
# Label recorded as the actor for changes made outside a web request (imports, scripts).
system_actor = ContextVar("audit_system_actor", default="")


@contextmanager
def acting_as(label):
    token = system_actor.set(label)
    try:
        yield
    finally:
        system_actor.reset(token)
