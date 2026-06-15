from fastapi import APIRouter, HTTPException

from api.db import fetch_okng_by_kind, fetch_okng_series, fetch_snapshot

router = APIRouter()


@router.get("/production/by-kind")
async def production_by_kind():
    """Latest OK/NG totals per machine TYPE (one row per kind),
    from efactory.v_okng_by_kind."""
    return await fetch_okng_by_kind()


@router.get("/production/{slug}")
async def production_for_machine(slug: str, date: str = ""):
    """Today's (or ?date=YYYY-MM-DD) OK/NG counts for a machine: latest cumulative
    totals + hourly trend, from efactory.production_counts."""
    res = await fetch_okng_series(slug, date)
    if res["latest"] is None and not res["trend"]:
        # Distinguish "unknown machine" from "no counts yet today".
        if await fetch_snapshot(slug) is None:
            raise HTTPException(status_code=404, detail="machine not found")
    return res
