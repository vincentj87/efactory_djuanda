"""
MTConnect helpers for the Mazak QTE-300MY turning center (192.168.0.160:5000).

The Mazak agent exposes standard MTConnect data items keyed by dataItemId.
Key items used:

  avail        device availability (AVAILABLE / UNAVAILABLE)
  exec         execution state (ACTIVE / READY / INTERRUPTED / STOPPED)
  mode         controller mode (AUTOMATIC / MANUAL / ...)
  pgm          active program name
  pc           cumulative part count (PartCountAct)
  tid          active tool number
  cs   Srpm    main spindle actual RPM
  sl   Sload   main spindle load %
  ctemp Stemp  spindle temperature °C
  cs2  S2rpm   sub-spindle RPM
  sl2  S2load  sub-spindle load %
  Sovr         spindle override %
  pfo  Fovr    feedrate override %
  pf   Fact    path feedrate actual
  atime        accumulated auto-op time (seconds, subType x:AUTO)
  ctime        accumulated cutting time (seconds, subType x:CUT)
  yltime       accumulated total/power-on time (seconds, subType x:TOTAL)
  xpw  Xpos    X work position (mm, European comma decimal)
  ypw  Ypos    Y work position (mm)
  zpw  Zpos    Z work position (mm)
  wpw  Wpos    W axis position (mm, sub-turret / counter-spindle)
"""
from __future__ import annotations

import logging
import xml.etree.ElementTree as ET

log = logging.getLogger(__name__)

_PLACEHOLDER_HOSTS = ("MAZAK_AGENT_HOST",)
_UNAVAILABLE = "UNAVAILABLE"


def mazak_configured(url: str) -> bool:
    """False while the URL is still the unconfigured placeholder host."""
    return bool(url) and not any(h in url for h in _PLACEHOLDER_HOSTS)


def _to_int(s: str, default: int = 0) -> int:
    try:
        return int(float(s.replace(",", ".")))
    except (TypeError, ValueError):
        return default


def _to_float(s: str, default: float = 0.0) -> float:
    try:
        return float(s)
    except (TypeError, ValueError):
        return default


def _f_eu(s: str, default: float = 0.0) -> float:
    """Parse a float that may use a European comma decimal separator."""
    try:
        return float(str(s).replace(",", "."))
    except (TypeError, ValueError):
        return default


def _secs_to_hms(secs: float) -> str:
    """Convert seconds to 'H:MM:SS' cumulative counter string."""
    s = max(0, int(secs))
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    return f"{h}:{m:02d}:{sec:02d}"


def parse_mazak(xml: str) -> dict:
    """Parse the Mazak agent's /current XML response.

    Returns:
      {
        "available": bool,
        "status":    "run" | "sb" | "off",
        "metrics":   { prog, part, tool, rpm, rpm2, feed, ovr, spindleOvr,
                       load, load2, spindleTemp, ax{X,Y,Z,W},
                       partCount, good, total,
                       autoOpTime, cuttingTime, powerOnTime,
                       _autoSecs, _cutSecs, _totalSecs },   # private: used by RealMazakIntegrex
      }
    """
    _empty = {
        "prog": "", "part": "0", "tool": "",
        "rpm": 0, "rpm2": 0, "feed": 0.0, "ovr": 0, "spindleOvr": 100,
        "load": 0.0, "load2": 0.0, "spindleTemp": 0.0,
        "ax": {"X": 0.0, "Y": 0.0, "Z": 0.0, "W": 0.0},
        "partCount": 0, "good": 0, "total": 0,
        "autoOpTime": "0:00:00", "cuttingTime": "0:00:00", "powerOnTime": "0:00:00",
        "_autoSecs": 0.0, "_cutSecs": 0.0, "_totalSecs": 0.0,
    }
    _fallback = {"available": False, "status": "off", "metrics": dict(_empty)}

    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        log.warning("parse_mazak: malformed XML (%s)", exc)
        return _fallback

    # Flatten every observation: dataItemId → text ("UNAVAILABLE" → "").
    items: dict[str, str] = {}
    for el in root.iter():
        di = el.get("dataItemId")
        if not di:
            continue
        text = (el.text or "").strip()
        items[di] = "" if text == _UNAVAILABLE else text

    available = items.get("avail", "") == "AVAILABLE"
    exec_state = items.get("exec", "")

    if not available:
        status = "off"
    elif exec_state == "ACTIVE":
        status = "run"
    else:
        status = "sb"

    prog = items.get("pgm", "") or ""
    part_count = _to_int(items.get("pc", "0"))
    tool = items.get("tid", "") or ""
    rpm = _to_int(items.get("cs", "0"))
    rpm2 = _to_int(items.get("cs2", "0"))
    spindle_load = _to_float(items.get("sl", "0"))
    spindle_load2 = _to_float(items.get("sl2", "0"))
    spindle_temp = _to_float(items.get("ctemp", "0"))
    feedrate = _to_float(items.get("pf", "0"))
    feedrate_ovr = _to_int(items.get("pfo", "0"))
    spindle_ovr = _to_int(items.get("Sovr", "100")) if items.get("Sovr", "") else 100

    auto_secs = _to_float(items.get("atime", "0"))
    cut_secs = _to_float(items.get("ctime", "0"))
    total_secs = _to_float(items.get("yltime", "0"))

    ax = {
        "X": _f_eu(items.get("xpw", "0")),
        "Y": _f_eu(items.get("ypw", "0")),
        "Z": _f_eu(items.get("zpw", "0")),
        "W": _f_eu(items.get("wpw", "0")),
    }

    metrics = {
        "prog": prog,
        "part": str(part_count),
        "tool": tool,
        "rpm": rpm,
        "rpm2": rpm2,
        "feed": feedrate,
        "ovr": feedrate_ovr,
        "spindleOvr": spindle_ovr,
        "load": spindle_load,
        "load2": spindle_load2,
        "spindleTemp": spindle_temp,
        "ax": ax,
        "partCount": part_count,
        "good": part_count,
        "total": part_count,
        "autoOpTime": _secs_to_hms(auto_secs),
        "cuttingTime": _secs_to_hms(cut_secs),
        "powerOnTime": _secs_to_hms(total_secs),
        # Private: consumed by RealMazakIntegrex for OEE/rh/ut, stripped before persist
        "_autoSecs": auto_secs,
        "_cutSecs": cut_secs,
        "_totalSecs": total_secs,
    }

    return {"available": available, "status": status, "metrics": metrics}
