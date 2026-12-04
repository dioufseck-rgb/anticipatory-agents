"""Native bridge with an optional domain-owned organization view.

The v0.9 file protocol, physical engine and replay machinery are unchanged.
The scoped runtime substitution is needed because the inherited runtime has
no organization-view hook. Only a domain explicitly implementing that hook
changes its public organization. No inherited source file is modified.
"""
from __future__ import annotations

from contextlib import contextmanager
from threading import RLock

from . import bridge as native
from .runtime import AgentRuntime as NativeRuntime


class AgentRuntime(NativeRuntime):
    def organization(self, state):
        self._check_state(state)
        implementation = getattr(self._api, "organization", None)
        if implementation is not None:
            return implementation(state)
        return super().organization(state)


_LOCK = RLock()


@contextmanager
def _runtime_scope():
    # One file session has one writer. The lock additionally serializes callers
    # sharing this Python process while the imported class binding is scoped.
    with _LOCK:
        previous = native.AgentRuntime
        native.AgentRuntime = AgentRuntime
        try:
            yield
        finally:
            native.AgentRuntime = previous


def start(*args, **kwargs):
    with _runtime_scope():
        return native.start(*args, **kwargs)


def step(*args, **kwargs):
    with _runtime_scope():
        return native.step(*args, **kwargs)


def replay(*args, **kwargs):
    with _runtime_scope():
        return native.replay(*args, **kwargs)


def inspect(*args, **kwargs):
    with _runtime_scope():
        return native.inspect(*args, **kwargs)


view = inspect
