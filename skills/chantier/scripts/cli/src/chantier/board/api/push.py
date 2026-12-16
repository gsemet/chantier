"""The API's push: what clients watch, and the loop that looks at it. `PushLoop.poll(now)` takes
the monotonic time (a test drives it with no sleep and no thread, as `ForgeLoop.poll`): every
`PUSH_EVERY_S`, or at once when the file watch wakes it (a project's files settled), for each topic
and arguments that someone watches, it reads the rev and, when it moved, sends the whole value once
to every watcher. A topic nobody watches costs nothing. `observed()` says whether any client
watches: the forge reader reads only then, and a board started with `--stop-idle` stops after a long
spell with none."""

from __future__ import annotations

import contextlib
import json
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from chantier.board import key as keys
from chantier.board import reads
from chantier.board.api import ops, protocol, times, topics
from chantier.board.context import Context
from chantier.core import clock
from chantier.core.errors import ChantierError

JOIN_S = 5.0
KEY_CLOSE = 4401  # the close code of a socket whose key was replaced
Sink = Callable[[dict[str, Any]], None]
UNKNOWN_TOPIC = "unknown topic {name!r}"
TOO_MANY_POLLS = f"too many long-polls: at most {times.MAX_POLLS} at once"


@dataclass(eq=False)  # hashable by identity: a set holds them
class Subscription:
    id: str
    topic: str
    args: Any  # the topic's checked arguments
    sink: Sink
    last: str | None  # the rev this watcher has
    access: str = (
        "write"  # `read`: the board topic's link carries the public key, never the private
    )


@dataclass
class Want:
    """One sub of a long-poll: the client's key, the topic, its arguments and the last rev seen."""

    key: str
    topic: str
    args: Any
    rev: str | None
    access: str = "write"


class PushLoop:
    def __init__(self, ctx: Context) -> None:
        self.ctx = ctx
        self._subs: set[Subscription] = set()
        self._lock = threading.Lock()
        self._next: float | None = None
        self._polls = 0  # long-polls held now
        self._boxes: set[_Box] = set()  # what each held long-poll waits on
        self._released = False  # the server stops: no long-poll is held any more
        self._polled: float | None = None  # the monotonic time a long-poll last ended or began
        self.woken = threading.Event()  # set by `wake`: the push thread passes at once

    def wake(self) -> None:
        """A project's files settled: the next pass runs now, not at the end of its 2 s."""
        with self._lock:
            self._next = None
        self.woken.set()

    def observed(self, now: float | None = None) -> bool:
        """At least one client watches: a subscription held (a WebSocket's, or a long-poll's
        while it is held), or a long-poll client that polled within `2 * HOLD_S` (between two
        polls it still watches). A WebSocket that has not said `hello` holds none."""
        now = time.monotonic() if now is None else now
        with self._lock:
            if self._subs or self._polls:
                return True
            return self._polled is not None and now - self._polled < 2 * times.hold_s()

    def watching(self) -> int:
        with self._lock:
            return len(self._subs)

    def subscribe(  # noqa: PLR0913, PLR0917 - the topic, its watcher, and who is watching
        self,
        name: str,
        args: Any,
        sink: Sink,
        last: str | None = None,
        sub_id: str = "",
        access: str = "write",
    ) -> Subscription | ops.Result:
        """Watch a topic: 404 for an unknown topic or project, 400 for bad arguments. The first
        event is sent at once when the value's rev is not `last` (always, for no `last`)."""
        model = protocol.TOPIC_ARGS.get(name)
        if model is None:
            return ops.fail(404, UNKNOWN_TOPIC.format(name=name))
        checked = ops.checked(model, args)
        if isinstance(checked, str):
            return ops.fail(400, checked)
        reading = topics.read(self.ctx, name, checked, last)
        if reading is None:
            return ops.fail(404, ops.NOT_FOUND)
        sub = Subscription(sub_id, name, checked, sink, reading[0], access)
        if reading[1] is not None:
            sink(self._event(sub, reading[0], reading[1]))
        with self._lock:
            self._subs.add(sub)
        return sub

    def unsubscribe(self, sub: Subscription) -> None:
        with self._lock:
            self._subs.discard(sub)

    def _event(self, sub: Subscription, rev: str, data: dict[str, Any]) -> dict[str, Any]:
        if sub.topic == "board" and sub.access != "write":
            data = reads.for_read_key(self.ctx, data)
        return {"sub": sub.id, "topic": sub.topic, "rev": rev, "data": data, "now": clock.now()}

    def due(self, now: float) -> bool:
        return self._next is None or now >= self._next

    def poll(self, now: float) -> None:
        """One look at every watched topic, when due; one read per topic, arguments and rev."""
        if not self.due(now):
            return
        self._next = now + times.push_every_s()
        self._close_stale_keys()
        with self._lock:
            subs = list(self._subs)  # a snapshot: sinks and unsubscribes change the set meanwhile
        groups: dict[tuple[str, str, str | None], list[Subscription]] = {}
        for sub in subs:
            key = (sub.topic, json.dumps(sub.args.model_dump(), sort_keys=True), sub.last)
            groups.setdefault(key, []).append(sub)
        for members in groups.values():
            self._send(members)

    def _close_stale_keys(self) -> None:
        """A WebSocket whose key is no longer the board's (`--new-key` while it runs, which
        replaces both) is closed with 4401 at this pass."""
        private, public = self.ctx.key.current(), self.ctx.key.read_current()
        for conn in list(self.ctx.sockets):
            current = private if conn.access == "write" else public
            if conn.welcomed and not keys.is_good(conn.credential, current):
                conn.drop(KEY_CLOSE)

    def _send(self, members: list[Subscription]) -> None:
        first = members[0]
        try:
            reading = topics.read(self.ctx, first.topic, first.args, first.last)
        except (OSError, ValueError, KeyError, ChantierError):
            return  # the record could not be read just now: the next pass looks again
        except Exception as e:  # one topic's fault never ends the loop, nor the server
            print(
                f"board: the API's push skipped {first.topic}: "
                f"{' '.join(str(e).split()) or type(e).__name__}",
                file=sys.stderr,
                flush=True,
            )
            return
        if reading is None or reading[1] is None:
            return
        for sub in members:
            sub.last = reading[0]
            try:
                sub.sink(self._event(sub, reading[0], reading[1]))
            except Exception:  # a sink that fails is a watcher that is gone
                self.unsubscribe(sub)

    def hold(
        self, wants: list[Want], seconds: float | None = None
    ) -> list[dict[str, Any]] | ops.Result:
        """A long-poll: answers at once with an event per sub whose rev is null or not the
        current one, else holds up to `seconds` (`HOLD_S`) for the loop to find one, and gives
        the events (none at the hold's end). The subs count as watching for the hold."""
        with self._lock:
            if self._polls >= times.MAX_POLLS:
                return ops.fail(429, TOO_MANY_POLLS)
            self._polls += 1
            self._polled = time.monotonic()
        try:
            return self._hold(wants, seconds)
        finally:
            with self._lock:
                self._polls -= 1
                self._polled = time.monotonic()

    def _hold(self, wants: list[Want], seconds: float | None) -> list[dict[str, Any]] | ops.Result:
        box = _Box()
        held: list[Subscription] = []
        for want in wants:
            got = self.subscribe(
                want.topic, want.args, box.sink(want.key), want.rev, access=want.access
            )
            if isinstance(got, ops.Result):
                for sub in held:
                    self.unsubscribe(sub)
                return got
            held.append(got)
        with self._lock:
            self._boxes.add(box)
            if self._released:
                box.arrived.set()
        box.arrived.wait(times.hold_s() if seconds is None else seconds)
        with self._lock:
            self._boxes.discard(box)
        for sub in held:
            self.unsubscribe(sub)
        return box.items

    def release(self) -> None:
        """The server stops: every held long-poll answers now, with the events it has, and none
        is held after. A worker thread left in its hold would keep the process."""
        with self._lock:
            self._released = True
            for box in self._boxes:
                box.arrived.set()


class _Box:
    """The events a long-poll has been sent, and the signal that one came."""

    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []
        self.arrived = threading.Event()

    def sink(self, key: str) -> Sink:
        def put(event: dict[str, Any]) -> None:
            data = {k: event[k] for k in ("topic", "rev", "data")}
            self.items.append({"key": key, **data})
            self.arrived.set()

        return put


class PushThread:
    """`PushLoop` in a daemon thread: a pass every `PUSH_EVERY_S`, or at once when woken. A loop
    that dies ends the server: `on_death` is called after an error line on stderr."""

    def __init__(
        self,
        loop: PushLoop,
        on_death: Callable[[], None],
        on_pass: Callable[[], None] | None = None,
    ) -> None:
        self.loop, self.on_death, self.on_pass = loop, on_death, on_pass
        self._done = threading.Event()
        self._thread = threading.Thread(target=self._run, name="api-push", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _run(self) -> None:
        try:
            while not self._done.is_set():
                self.loop.woken.wait(times.push_every_s())
                self.loop.woken.clear()
                if self._done.is_set():
                    return
                self.loop.poll(time.monotonic())
                self._pass()
        except Exception as e:
            print(
                f"board: the API's push stopped: {' '.join(str(e).split()) or type(e).__name__}",
                file=sys.stderr,
                flush=True,
            )
            self.on_death()

    def _pass(self) -> None:
        if self.on_pass is not None:
            with contextlib.suppress(OSError):  # the next pass tries again
                self.on_pass()

    def stop(self) -> None:
        self._done.set()
        self.loop.woken.set()
        if self._thread.is_alive() and self._thread is not threading.current_thread():
            self._thread.join(JOIN_S)
