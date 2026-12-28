"""The socket of the Chantier Board: bound before anything is printed, a port held said, and
bound again after a failed accept."""

from __future__ import annotations

import asyncio
import errno
import ipaddress
import socket
import sys
from collections.abc import Awaitable, Callable
from typing import Any

from chantier.core.errors import EXIT_EXTERNAL, ChantierError
from chantier.playbook.board_check import MAX_PORT

TAKES_PORT = "board: port {port} is held by {holder}: this one takes port {free}"
NO_FREE_PORT = "no free port from {port} to {last} on {host}: pass --port <n> (0: any free port)"
WSAEADDRINUSE = 10048  # Windows' "address in use"
WSAEACCES = 10013  # Windows' "access denied": a port in a reserved range, or held exclusively
PROBE_S = 0.2  # how long the held-anywhere check waits for a listener to accept
ACCEPT_FAILED = "Accept failed on a socket"  # asyncio's report as it closes a listener (Windows)
# asyncio's own task on the same accept, which nothing reads: a second report of the one failure
ACCEPT_TASK = "IocpProactor.accept.<locals>.accept_coro"
REOPEN_GAP_S = 1.0  # at least this long between two tries to listen again
REOPEN_TRIES = 5  # a refusal other than a port held: tried this many times, then the board stops
LISTENS_AGAIN = "board: an accept failed ({why}); the board still listens"
GIVES_UP = (
    "board: an accept failed ({why}) and port {port} cannot be listened on again ({reason}): "
    "the board stops"
)


def _held(e: OSError) -> bool:
    """A port that is held, or that Windows denies: the walk goes on past it."""
    return e.errno == errno.EADDRINUSE or getattr(e, "winerror", None) in (WSAEADDRINUSE, WSAEACCES)


def not_started(reason: object) -> ChantierError:
    return ChantierError(f"board not started: {' '.join(str(reason).split())}", EXIT_EXTERNAL)


def _held_elsewhere(host: str, port: int) -> bool:
    """A listener on this port at any address of the host's family: a connect to the loopback
    (and to the host, when it is a specific address) is accepted. A bind alone does not tell:
    whether a specific address may share a port with a wildcard one differs on Windows, macOS and
    Linux. A name that is no address (a test's) is never held here."""
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    loopback = "::1" if isinstance(address, ipaddress.IPv6Address) else "127.0.0.1"
    where = [loopback] + ([] if address.is_unspecified or str(address) == loopback else [host])
    for each in where:
        probe = socket.socket(
            socket.AF_INET6 if isinstance(address, ipaddress.IPv6Address) else socket.AF_INET
        )
        probe.settimeout(PROBE_S)
        try:
            if probe.connect_ex((each, port)) == 0:
                return True
        except (OSError, OverflowError):
            pass
        finally:
            probe.close()
    return False


def _open(host: str, port: int) -> socket.socket:
    """One socket, bound and listening, or the OSError of its bind. On Windows SO_REUSEADDR lets a
    second socket take a port in use: never there, where the socket is exclusive instead (no
    other process shares its port, whatever address it binds)."""
    sock = socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET, socket.SOCK_STREAM)
    try:
        if sys.platform == "win32":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
        sock.listen(socket.SOMAXCONN)
    except (OSError, OverflowError):
        sock.close()
        raise
    return sock


def _stop_or_walk(
    e: OSError | OverflowError,
    last: int,
    held: Callable[[], str] | None,
    walking: bool,
    none_free: str,
) -> None:
    """Returns when the walk goes on past `last`; else raises the refusal."""
    is_held = isinstance(e, OSError) and _held(e)
    if is_held and walking:
        if last >= MAX_PORT:
            raise not_started(none_free) from e
        return
    raise not_started(held() if is_held and held is not None else e) from e


class Relisten:
    """What keeps a board listening. On Windows one accept that fails (`WinError 64`: the client
    left before it was accepted) makes asyncio report it and close the listening socket for good,
    the server still saying it serves. This loop exception handler then binds a new exclusive
    socket at the same address and gives it to `serve`; the connections already open are not
    touched. A port taken meanwhile ends the board (`stop`), with its reason on stderr."""

    def __init__(
        self,
        serve: Callable[[socket.socket], Awaitable[None]],
        stopping: Callable[[], bool],
        stop: Callable[[], None],
    ) -> None:
        self.serve, self.stopping, self.stop = serve, stopping, stop
        self._timer: asyncio.TimerHandle | None = None
        self._task: asyncio.Task[None] | None = None
        self._last: float | None = None  # the loop's time of the last try
        self._failed = 0  # tries in a row that could not listen

    def handle(self, loop: asyncio.AbstractEventLoop, context: dict[str, Any]) -> None:
        """The loop's exception handler: a failed accept is answered here, the rest as ever."""
        task = context.get("future")
        coro = task.get_coro() if isinstance(task, asyncio.Task) else None
        if getattr(coro, "__qualname__", "") == ACCEPT_TASK:
            return  # the board's line says it: no "never retrieved" traceback beside it
        listener = context.get("socket")
        if context.get("message") != ACCEPT_FAILED or listener is None:
            loop.default_exception_handler(context)
            return
        address = listener.getsockname()  # before asyncio closes it, once this returns
        self._later(loop, address[0], address[1], context.get("exception"))

    def _later(self, loop: asyncio.AbstractEventLoop, host: str, port: int, error: object) -> None:
        """One try, at once, or `REOPEN_GAP_S` after the last one: no spin."""
        if self._timer is not None or self.stopping():
            return
        wait = 0.0 if self._last is None else max(0.0, self._last + REOPEN_GAP_S - loop.time())

        def go() -> None:
            self._timer = None
            if not self.stopping():
                self._last = loop.time()
                self._task = loop.create_task(self._listen(loop, host, port, error))

        self._timer = loop.call_later(wait, go)

    async def _listen(
        self, loop: asyncio.AbstractEventLoop, host: str, port: int, error: object
    ) -> None:
        why = " ".join(str(error).split())
        sock = None
        try:
            sock = _open(host, port)
            await self.serve(sock)
        except Exception as e:  # never left in the task: the board would stay deaf in silence
            if sock is not None:
                sock.close()
            self._failed += 1
            if (isinstance(e, OSError) and _held(e)) or self._failed >= REOPEN_TRIES:
                reason = " ".join(str(e).split())
                print(GIVES_UP.format(why=why, port=port, reason=reason), file=sys.stderr)
                sys.stderr.flush()
                self.stop()
            else:
                self._later(loop, host, port, error)
            return
        self._failed = 0
        print(LISTENS_AGAIN.format(why=why), file=sys.stderr, flush=True)

    async def close(self) -> None:
        """The board stops: no try left to run, the one running ended."""
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None
        if self._task is not None:
            await self._task


def bind(
    host: str,
    port: int,
    held: Callable[[], str] | None = None,
    holder: Callable[[], str] | None = None,
) -> socket.socket:
    """The socket, bound and listening before anything is printed (a client that connects on the
    start line is queued). A port held fails here with `held()`'s text. With `holder` (the default
    port only), the walk goes on to the next port while one is held, up to MAX_PORT, and the line
    that names the default port's holder (`holder()`) is printed once a later port is kept."""
    last = port
    none_free = NO_FREE_PORT.format(port=port, last=MAX_PORT, host=host)
    while True:
        try:
            if _held_elsewhere(host, last):
                raise OSError(errno.EADDRINUSE, "address already in use")
            sock = _open(host, last)
        except (OSError, OverflowError) as e:
            _stop_or_walk(e, last, held, holder is not None, none_free)
            last += 1
            continue
        if holder is not None and last != port:
            print(TAKES_PORT.format(port=port, holder=holder(), free=last), flush=True)
        return sock
