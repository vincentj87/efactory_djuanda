import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from api import settings as ui_settings
from api.db import fetch_all_snapshots, fetch_snapshot, get_pool

log = logging.getLogger(__name__)
router = APIRouter()

_connections: set[WebSocket] = set()


async def broadcast(msg: dict) -> None:
    data = json.dumps(msg, default=str)
    dead: set[WebSocket] = set()
    for ws in _connections:
        try:
            await ws.send_text(data)
        except Exception:
            dead.add(ws)
    _connections.difference_update(dead)


def _on_notify(_conn, _pid, _channel, slug: str) -> None:
    try:
        asyncio.get_event_loop().create_task(_send_update(slug))
    except Exception:
        log.exception("_on_notify scheduling failed for slug=%s", slug)


async def _send_update(slug: str) -> None:
    try:
        snap = await fetch_snapshot(slug)
        if snap:
            await broadcast({"type": "update", "slug": slug, "snapshot": snap})
    except Exception:
        log.exception("_send_update failed for slug=%s", slug)


async def start_listener() -> None:
    pool = await get_pool()
    conn = await pool.acquire()
    try:
        await conn.add_listener("telemetry", _on_notify)
        log.info("LISTEN telemetry ready")
        while True:
            await asyncio.sleep(3600)
    except asyncio.CancelledError:
        pass
    finally:
        try:
            await conn.remove_listener("telemetry", _on_notify)
        except Exception:
            pass
        await pool.release(conn)


@router.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    _connections.add(ws)
    try:
        snaps = await fetch_all_snapshots()
        await ws.send_text(json.dumps({"type": "snapshot", "machines": snaps}, default=str))
        # Push the shared UI settings so this client matches every other screen.
        await ws.send_text(json.dumps({"type": "settings", "settings": ui_settings.get()}, default=str))
        while True:
            raw = await ws.receive_text()
            # Clients send {"type":"set_settings","settings":{...}} when the user
            # toggles theme / sidebar. Apply, persist, then broadcast to everyone
            # (including the sender) so all screens stay in lockstep.
            try:
                msg = json.loads(raw)
            except (ValueError, TypeError):
                continue
            if isinstance(msg, dict) and msg.get("type") == "set_settings":
                new_state = ui_settings.apply_patch(msg.get("settings") or {})
                await broadcast({"type": "settings", "settings": new_state})
    except WebSocketDisconnect:
        pass
    finally:
        _connections.discard(ws)
