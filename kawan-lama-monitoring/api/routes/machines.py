from fastapi import APIRouter, HTTPException, Query

from api.db import (
    fetch_all_snapshots,
    fetch_availability,
    fetch_history,
    fetch_logging,
    fetch_snapshot,
    fetch_status_by_kind,
    fetch_status_current,
)

router = APIRouter()

_SUMMARY_KEYS = ("slug", "name", "type", "kind", "zone", "status", "updatedAt", "rh", "ut", "kw")


@router.get("/machines")
async def list_machines():
    snaps = await fetch_all_snapshots()
    return [{k: s[k] for k in _SUMMARY_KEYS} for s in snaps]


@router.get("/status")
async def status_current():
    """Current status of every machine (one row each), straight from
    efactory.machine_status_current — the same table the floor plan mirrors."""
    return await fetch_status_current()


@router.get("/status/by-kind")
async def status_by_kind():
    """Status rolled up per machine TYPE: run/sb/off counts per kind."""
    return await fetch_status_by_kind()


@router.get("/machines/{slug}")
async def get_machine(slug: str):
    snap = await fetch_snapshot(slug)
    if snap is None:
        raise HTTPException(status_code=404, detail="machine not found")
    return snap


@router.get("/machines/{slug}/history")
async def get_history(
    slug: str,
    metric: str = "",
    from_: str = Query(default="", alias="from"),
    to: str = "",
    bucket: int = Query(default=0, ge=0, le=3600),
):
    """Telemetry history for one metric. With ?bucket=N (seconds) the value is
    averaged per N-second window in SQL — use for numeric metrics sampled
    faster than the 1000-row cap (e.g. the CMM's 1 Hz temperature)."""
    return await fetch_history(slug, metric, from_, to, bucket)


@router.get("/machines/{slug}/logging")
async def get_logging(slug: str, limit: int = Query(default=100, ge=1, le=1000)):
    """Latest raw rows from the machine's native logging table
    (public.loggingtable_<slug>, Mitsubishi-logger format). CNC rows are pushed
    by the collector's mock/external writer; the Mitutoyo CMM rows come from
    the MTConnect adapter. Newest first, native column names preserved."""
    rows = await fetch_logging(slug, limit)
    if rows is None:
        raise HTTPException(status_code=404, detail="no native logging table for this machine")
    return rows


@router.get("/machines/{slug}/availability")
async def get_availability(slug: str, date: str = ""):
    """Today's (or ?date=YYYY-MM-DD) run/standby/off split for the status timeline,
    derived from efactory.machine_status."""
    return await fetch_availability(slug, date)
