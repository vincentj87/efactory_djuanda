import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from api import settings as ui_settings
from api.db import close_pool
from api.routes import energy, machines, oee, production
from api.ws import router as ws_router, start_listener

log = logging.getLogger(__name__)


async def _oee_vmx1020_loop() -> None:
    """Background task: compute real VMX1020 OEE from loggingtable_vmx1020 every
    60s and write to public.oee_vmx1020. Replaces the separate
    'python -m collector.oee_vmx1020' process — runs inside the API automatically."""
    from collector.oee_vmx1020 import compute_once
    from collector.db import get_pool as _collector_pool

    # Ensure the target table exists before the first compute tick.
    pool = await _collector_pool()
    await pool.execute(
        "CREATE TABLE IF NOT EXISTS public.oee_vmx1020 ("
        "time timestamp without time zone PRIMARY KEY, "
        "availability numeric(10,4), performance numeric(10,4), "
        "quality numeric(10,4), oee numeric(10,4))"
    )
    log.info("oee_vmx1020 background job: started (interval=60s)")
    while True:
        try:
            await compute_once()
        except asyncio.CancelledError:
            log.info("oee_vmx1020 background job: stopping")
            raise
        except Exception:
            log.exception("oee_vmx1020 background job: compute tick failed")
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ui_settings.load()  # restore shared theme/sidebar from disk
    listener_task = asyncio.create_task(start_listener())
    oee_task = asyncio.create_task(_oee_vmx1020_loop())
    yield
    listener_task.cancel()
    oee_task.cancel()
    await close_pool()


app = FastAPI(title="Kawan Lama e-Factory API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    # Accept any local-network origin on any port (localhost, 127.0.0.1, and the
    # private LAN ranges 10/8, 172.16/12, 192.168/16). This is deliberately broad
    # so the dashboard keeps receiving API/WebSocket data no matter what LAN IP the
    # host machine gets (DHCP / different venue network). A hardcoded IP here breaks
    # the moment the address changes — that recurring bug is why this is a regex.
    allow_origin_regex=(
        r"http://(localhost|127\.0\.0\.1"
        r"|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
        r"|192\.168\.\d{1,3}\.\d{1,3}"
        r"|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})"
        r"(:\d+)?"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/time")
def server_time():
    """Current wall-clock time of the host machine (the computer running this API).

    The dashboard runs on smart TVs whose own clock/timezone are often
    unconfigured and wrong. Clients use this so the on-screen date/time always
    follow the host computer instead of the TV's local clock. We return both the
    absolute instant (epoch_ms) and the host's UTC offset so the client can
    reconstruct the wall clock without trusting the TV's timezone at all.
    """
    now = datetime.now().astimezone()
    return {
        "epoch_ms": int(now.timestamp() * 1000),
        "utc_offset_minutes": int(now.utcoffset().total_seconds() // 60),
    }


app.include_router(machines.router, prefix="/api")
app.include_router(oee.router, prefix="/api")
app.include_router(production.router, prefix="/api")
app.include_router(energy.router, prefix="/api")
app.include_router(ws_router)
