from fastapi import APIRouter

from fastapi import HTTPException

from api.db import (
    fetch_mv1200s_live,
    fetch_oee_by_kind,
    fetch_oee_series,
    fetch_oee_vmx1020_history,
    fetch_vmc1160_history,
    fetch_vmc1160_live,
    fetch_vmx1020_live,
)

router = APIRouter()


# NOTE: must be registered before /oee/{slug} or "by-kind" is eaten as a slug.
@router.get("/oee/by-kind")
async def oee_by_kind():
    """Latest OEE rolled up per machine TYPE (one row per kind),
    from efactory.v_oee_by_kind."""
    return await fetch_oee_by_kind()


# Native VMX1020 OEE history (public.oee_vmx1020) with a per-day picker. Two path
# segments, so it never collides with /oee/{slug}; registered here for clarity.
@router.get("/oee/vmx1020/history")
async def oee_vmx1020_history(date: str = ""):
    """Day-selectable OEE history for the Feeler VMX1020, read from the native
    public.oee_vmx1020 table. Returns available days + the chosen day's
    summary, latest sample, and hourly trend."""
    return await fetch_oee_vmx1020_history(date)


# Live machining data for the Feeler VMX-1020, straight from its native logger
# table (public.loggingtable_vmx1020). Two path segments so it never collides
# with /oee/{slug}. Feeds the VMX-1020 detail page.
@router.get("/oee/vmx1020/live")
async def oee_vmx1020_live():
    """Latest spindle/program/cycle/auto-op/cutting/power-on/part-count/NC-state
    row from public.loggingtable_vmx1020 (the real Mitsubishi logger)."""
    data = await fetch_vmx1020_live()
    if data is None:
        raise HTTPException(status_code=404, detail="no loggingtable_vmx1020 rows yet")
    return data


@router.get("/oee/mv1200s/live")
async def oee_mv1200s_live():
    """Latest live machining data for the MV1200S wire-cut EDM — all fields from
    public.loggingtable_mv1200s (written every ~2s by the MTConnect collector)."""
    data = await fetch_mv1200s_live()
    if data is None:
        raise HTTPException(status_code=404, detail="no loggingtable_mv1200s rows yet")
    return data


@router.get("/oee/vmc1160/history")
async def oee_vmc1160_history(limit: int = 120):
    """Recent power and spindle speed readings from public.loggingtable_vmc1160,
    oldest-first as a time series for the detail-page trend charts."""
    return await fetch_vmc1160_history(limit)


@router.get("/oee/vmc1160/live")
async def oee_vmc1160_live():
    """Latest live machining data for the GUT VMC1160 — all 13 sensor columns
    from public.loggingtable_vmc1160 (real Mitsubishi logger)."""
    data = await fetch_vmc1160_live()
    if data is None:
        raise HTTPException(status_code=404, detail="no loggingtable_vmc1160 rows yet")
    return data


@router.get("/oee/{slug}")
async def get_oee(slug: str, date: str = ""):
    """Today's (or ?date=YYYY-MM-DD) OEE for a machine: hourly trend + latest A/P/Q,
    read from efactory.oee_intervals."""
    return await fetch_oee_series(slug, date)
