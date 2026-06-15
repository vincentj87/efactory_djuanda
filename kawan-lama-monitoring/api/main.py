import asyncio
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from api import settings as ui_settings
from api.db import close_pool
from api.routes import energy, machines, oee, production
from api.ws import router as ws_router, start_listener


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ui_settings.load()  # restore shared theme/sidebar from disk
    task = asyncio.create_task(start_listener())
    yield
    task.cancel()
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

app.include_router(machines.router, prefix="/api")
app.include_router(oee.router, prefix="/api")
app.include_router(production.router, prefix="/api")
app.include_router(energy.router, prefix="/api")
app.include_router(ws_router)
