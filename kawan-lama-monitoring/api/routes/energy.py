from datetime import date as _date

from fastapi import APIRouter

from api.db import get_pool

router = APIRouter()

_CO2_KG_PER_KWH = 0.82  # Indonesia grid emission factor


@router.get("/energy")
async def get_energy(date: str = ""):
    pool = await get_pool()
    async with pool.acquire() as conn:
        if date:
            day_cond, month_cond = "DATE(ts) = $1::date", "DATE_TRUNC('month', ts) = DATE_TRUNC('month', $1::date)"
            p1: list = [_date.fromisoformat(date)]
        else:
            day_cond, month_cond = "DATE(ts) = CURRENT_DATE", "DATE_TRUNC('month', ts) = DATE_TRUNC('month', CURRENT_DATE)"
            p1 = []

        rows = await conn.fetch(
            f"""SELECT scope, ref, SUM(kwh) AS kwh, MAX(kw) AS peak_kw
                FROM efactory.energy_readings
                WHERE {day_cond}
                GROUP BY scope, ref ORDER BY scope, ref""",
            *p1,
        )
        month_row = await conn.fetchrow(
            f"SELECT SUM(kwh) AS kwh FROM efactory.energy_readings WHERE {month_cond}",
            *p1,
        )
        trend_rows = await conn.fetch(
            f"""SELECT DATE_TRUNC('hour', ts) AS hour, SUM(kwh) AS kwh
                FROM efactory.energy_readings
                WHERE {day_cond}
                GROUP BY hour ORDER BY hour""",
            *p1,
        )
        area_hour_rows = await conn.fetch(
            f"""SELECT ref, DATE_TRUNC('hour', ts) AS hour, AVG(kw) AS kw
                FROM efactory.energy_readings
                WHERE {day_cond} AND scope = 'area'
                GROUP BY ref, hour ORDER BY ref, hour""",
            *p1,
        )

    total_kwh = sum(float(r["kwh"] or 0) for r in rows)
    # Real hourly kW breakdown per area for the area sparkline bars.
    bars_by_area: dict[str, list[dict]] = {}
    for r in area_hour_rows:
        bars_by_area.setdefault(r["ref"], []).append(
            {"name": f"{r['hour'].hour}h", "value": round(float(r["kw"] or 0), 2)}
        )
    areas = [
        {
            "name": r["ref"],
            "kwh": round(float(r["kwh"] or 0), 2),
            "kw": round(float(r["peak_kw"] or 0), 2),
            "bars": bars_by_area.get(r["ref"], []),
        }
        for r in rows if r["scope"] == "area"
    ]
    trend = [
        {"ts": r["hour"].isoformat(), "kwh": round(float(r["kwh"] or 0), 2)}
        for r in trend_rows
    ]

    # Peak demand attributed to the area drawing the most power today, so the UI
    # can show *where* it peaks (each area also carries its own peak in kw, which
    # makes a per-area anomaly easy to spot).
    peak_area = max(areas, key=lambda a: a["kw"], default=None)
    peak_kw = peak_area["kw"] if peak_area else 0.0
    peak_area_name = peak_area["name"] if peak_area else ""

    return {
        "today": round(total_kwh, 2),
        "month": round(float((month_row["kwh"] if month_row else None) or 0), 2),
        "peak": round(peak_kw, 2),
        "peakArea": peak_area_name,
        "co2": round(total_kwh * _CO2_KG_PER_KWH, 2),
        "areas": areas,
        "trend": trend,
    }
