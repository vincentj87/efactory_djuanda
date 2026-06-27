"""
MTConnect helpers for the Mitsubishi MV1200S wire-cut EDM (192.168.0.180:5000).

The MV1200S agent dumps the machine's raw Mitsubishi-logger registers as vendor
extension data items. The *named* s_INFO_* / s_MACHININGPOSITION_* /
s_ACTIVEPROGRAMHEADER_* items are the meaningful ones:

  s_INFO_001  job name          "PANAH 4 CUT 50MM"
  s_INFO_002  material          "STEEL"
  s_INFO_006  taper mode        "VARYING"
  s_INFO_007  wire offset (mm)  2.7710
  s_INFO_008  machining time    "H:MM:SS" cumulative cut time
  s_INFO_009  plate thickness   36.0 mm
  s_INFO_010  surface roughness 14.5 (Rz target)
  s_INFO_012  wire direction    "RH" (right-hand) / "LH"
  s_INFO_013  wire diameter     0.25 mm
  s_INFO_014  spark mode        "BS" (back-spark)
  s_INFO_015  work coordinate   "G54(4)"
  s_MACHININGPOSITION_001-005   X, Y, Z, U, V live axes
  s_ACTIVEPROGRAMHEADER_001-005 current-pass + M-code lines
  Availability                  device availability event
"""
from __future__ import annotations

import logging
import xml.etree.ElementTree as ET

log = logging.getLogger(__name__)

# Placeholder host — means "no real MV1200S agent yet".
_PLACEHOLDER_HOSTS = ("MV1200_AGENT_HOST",)
_UNAVAILABLE = "UNAVAILABLE"

# s_INFO_* index -> (friendly key, type). 1-based to match agent name suffixes.
_INFO_FIELDS: dict[int, tuple[str, str]] = {
    1:  ("job",          "str"),   # part/job name        "PANAH 4 CUT 50MM"
    2:  ("material",     "str"),   # workpiece material   "STEEL"
    6:  ("taper",        "str"),   # taper mode           "VARYING"
    7:  ("wireOffset",   "float"), # wire offset mm       2.7710
    8:  ("machiningTime","str"),   # cumulative cut time  "H:MM:SS"
    9:  ("plateThk",     "float"), # plate thickness mm   36.0
    10: ("roughness",    "float"), # surface roughness Rz 14.5
    12: ("wireMode",     "str"),   # wire direction       "RH"/"LH"
    13: ("wireDia",      "float"), # wire diameter mm     0.25
    14: ("sparkMode",    "str"),   # spark mode           "BS"
    15: ("workCoord",    "str"),   # work coordinate      "G54(4)"
}
# s_MACHININGPOSITION_* order: X, Y, Z, U, V (rest unused).
_AXIS_NAMES = ["X", "Y", "Z", "U", "V"]


def mv1200_configured(url: str) -> bool:
    """False while the URL is still the unconfigured placeholder host."""
    return bool(url) and not any(h in url for h in _PLACEHOLDER_HOSTS)


def _f(s: str, default: float = 0.0) -> float:
    try:
        return float(s)
    except (TypeError, ValueError):
        return default


def parse_mv1200(xml: str) -> dict:
    """Map the agent's /current response to ``{"available": bool, "metrics": {...}}``.

    ``available`` is the device Availability event; when False the machine is off
    or the adapter is down and metrics are all blank/zero. The metrics dict is
    written into telemetry and rendered by the frontend EDM panel. The ``logging``
    sub-dict contains the exact values for write_edm_logging() in collector/db.py.
    """
    _empty_metrics = {
        "edm": True,
        "job": "", "material": "", "taper": "", "machiningTime": "",
        "plateThk": 0.0, "wireDia": 0.0, "wireOffset": 0.0,
        "roughness": 0.0, "wireMode": "", "sparkMode": "", "workCoord": "",
        "prog": "", "progLines": [], "axes": {},
    }
    empty = {"available": False, "metrics": _empty_metrics.copy(), "logging": None}
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        log.warning("parse_mv1200: malformed XML (%s)", exc)
        return empty

    # Flatten every named observation: name -> text (UNAVAILABLE -> "").
    items: dict[str, str] = {}
    available = False
    for el in root.iter():
        local = el.tag.rsplit("}", 1)[-1]
        text = (el.text or "").strip()
        if local == "Availability":
            available = text == "AVAILABLE"
            continue
        name = el.get("name")
        if name:
            items[name] = "" if text == _UNAVAILABLE else text

    metrics: dict = {"edm": True}
    for idx, (key, typ) in _INFO_FIELDS.items():
        raw = items.get(f"s_INFO_{idx:03d}", "")
        metrics[key] = _f(raw) if typ == "float" else raw

    axes: dict[str, float] = {}
    for i, axis in enumerate(_AXIS_NAMES, start=1):
        raw = items.get(f"s_MACHININGPOSITION_{i:03d}", "")
        if raw != "":
            axes[axis] = round(_f(raw), 4)
    metrics["axes"] = axes

    prog_lines = [
        items[f"s_ACTIVEPROGRAMHEADER_{i:03d}"]
        for i in range(1, 6)
        if items.get(f"s_ACTIVEPROGRAMHEADER_{i:03d}")
    ]
    metrics["progLines"] = prog_lines
    metrics["prog"] = prog_lines[0] if prog_lines else ""

    logging_row = {
        "available": available,
        "job":          metrics.get("job", ""),
        "material":     metrics.get("material", ""),
        "taper":        metrics.get("taper", ""),
        "machining_time": metrics.get("machiningTime", ""),
        "plate_thk":    metrics.get("plateThk", 0.0),
        "wire_dia":     metrics.get("wireDia", 0.0),
        "wire_offset":  metrics.get("wireOffset", 0.0),
        "roughness":    metrics.get("roughness", 0.0),
        "wire_mode":    metrics.get("wireMode", ""),
        "spark_mode":   metrics.get("sparkMode", ""),
        "work_coord":   metrics.get("workCoord", ""),
        "pos_x": axes.get("X", 0.0), "pos_y": axes.get("Y", 0.0),
        "pos_z": axes.get("Z", 0.0), "pos_u": axes.get("U", 0.0),
        "pos_v": axes.get("V", 0.0),
        "prog_header": prog_lines[0] if prog_lines else "",
        "mcodes": ", ".join(prog_lines[1:]) if len(prog_lines) > 1 else "",
    }

    return {"available": available, "metrics": metrics, "logging": logging_row}
