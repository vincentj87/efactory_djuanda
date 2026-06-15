from fastapi import APIRouter

from api.db import fetch_oee_by_kind, fetch_oee_series

router = APIRouter()


# NOTE: must be registered before /oee/{slug} or "by-kind" is eaten as a slug.
@router.get("/oee/by-kind")
async def oee_by_kind():
    """Latest OEE rolled up per machine TYPE (one row per kind),
    from efactory.v_oee_by_kind."""
    return await fetch_oee_by_kind()


@router.get("/oee/{slug}")
async def get_oee(slug: str, date: str = ""):
    """Today's (or ?date=YYYY-MM-DD) OEE for a machine: hourly trend + latest A/P/Q,
    read from efactory.oee_intervals."""
    return await fetch_oee_series(slug, date)
