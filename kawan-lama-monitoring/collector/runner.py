"""
The per-machine run loop, shared by every machine the gate runs.

The whole collector is one process (``python -m collector``), and inside it each
machine is one task. ``serve()`` is that task's body: it runs a single machine's
tick forever, isolating and backing off on errors so one bad read never stops
the other machines. ``run()`` is the tiny event-loop entrypoint the gate uses
(loads .env, runs the coroutine, handles Ctrl+C cleanly).
"""
import asyncio
import logging
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any

from dotenv import load_dotenv

log = logging.getLogger(__name__)

# When a tick keeps failing (source down, DB unreachable) we back off to this
# interval instead of hammering the failing dependency every tick.
DEFAULT_RETRY_S = 15.0


async def serve(
    name: str,
    tick: Callable[[], Awaitable[None]],
    *,
    interval_s: float,
    retry_s: float = DEFAULT_RETRY_S,
) -> None:
    """Run ``tick`` forever for a single machine, isolating errors.

    ``tick`` is an async, no-argument callable that performs exactly one poll +
    write cycle. A failing tick is logged once and retried every ``retry_s``;
    recovery is logged once too. The loop only ever exits via cancellation
    (Ctrl+C / process stop), so a healthy collector runs until told to stop —
    and a sick one keeps trying to heal on its own.
    """
    log.info("%s collector: started (interval=%.1fs)", name, interval_s)
    healthy = True
    while True:
        try:
            await tick()
            if not healthy:
                log.info("%s collector: recovered", name)
                healthy = True
            await asyncio.sleep(interval_s)
        except asyncio.CancelledError:
            log.info("%s collector: stopping", name)
            raise
        except Exception as exc:  # noqa: BLE001 — isolation is the whole point
            if healthy:
                log.warning(
                    "%s collector: tick failed (%s) - retrying every %.0fs, "
                    "further errors suppressed until it recovers",
                    name, exc, retry_s,
                )
                healthy = False
            await asyncio.sleep(retry_s)


def run(coro: Coroutine[Any, Any, None]) -> None:
    """``__main__`` entrypoint for every collector program.

    Loads ``.env``, configures logging, and runs ``coro`` until it completes or
    Ctrl+C is pressed. Keep each collector's ``if __name__ == "__main__":`` block
    a one-liner that calls this.
    """
    load_dotenv()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    try:
        asyncio.run(coro)
    except KeyboardInterrupt:
        pass
