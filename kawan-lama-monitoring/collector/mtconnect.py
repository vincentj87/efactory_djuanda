"""
MTConnect helpers for the Mitutoyo CMM (the one real source that already exists).

``parse_mtconnect()`` turns the agent's <MTConnectStreams> /current XML response
(captured example: sample_mtconnect.xml) into the same flat metrics dict the
dummy CMM produces, so real and dummy CMM data persist through the exact same
path. ``cmm_configured()`` tells the gate whether a real agent URL is set.

Moved verbatim from the old adapters/mtconnect.py — parsing logic unchanged.
"""
from __future__ import annotations

import logging
import xml.etree.ElementTree as ET

log = logging.getLogger(__name__)

# Placeholder host shipped in .env.example — means "no real CMM agent configured".
_PLACEHOLDER_HOSTS = ("CMM_AGENT_HOST",)

_UNAVAILABLE = "UNAVAILABLE"
# The agent reports unset ProcessTime observations as the Unix epoch.
_EPOCH_PREFIX = "1970-01-01"

_EMPTY_METRICS = {
    "exec": "", "mode": "", "funcMode": "",
    "prog": "—", "part": "—", "serial": "",
    "temp": 0.0,
    "charAll": 0, "charGood": 0, "charBad": 0, "passRate": 0.0,
    "plannedRep": None, "remainingRep": None,
    "startTime": "", "endTime": "",
    "errorText": "", "condition": "",
}


def cmm_configured(url: str) -> bool:
    """False while the CMM URL is still the unconfigured placeholder."""
    return not any(h in url for h in _PLACEHOLDER_HOSTS)


def _to_float(s: str, default: float = 0.0) -> float:
    try:
        return float(s)
    except (TypeError, ValueError):
        return default


def _to_int(s: str, default: int = 0) -> int:
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return default


def _process_time(s: str) -> str:
    """Normalize a ProcessTime observation; epoch-zero means 'not set'."""
    return "" if not s or s.startswith(_EPOCH_PREFIX) else s


def parse_mtconnect(xml: str) -> dict:
    """
    Map the agent's /current response to:
      { "status": "run"|"sb"|"off",
        "metrics": CmmMetrics,
        "rh": float, "ut": float, "kw": float }

    rh/ut/kw stay 0 — the agent publishes no runtime/utilization/power data;
    the dashboard derives the runtime split from machine_status history.
    """
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        log.warning("parse_mtconnect: malformed XML (%s)", exc)
        return {"status": "sb", "rh": 0.0, "ut": 0.0, "kw": 0.0,
                "metrics": dict(_EMPTY_METRICS)}

    # Flatten every observation into dataItemId -> text; UNAVAILABLE -> "".
    # Condition elements carry their state in the TAG name (Normal/Warning/Fault).
    items: dict[str, str] = {}
    condition = ""
    for el in root.iter():
        di = el.get("dataItemId")
        if not di:
            continue
        if di == "StatusCondMotionProgram":
            condition = el.tag.rsplit("}", 1)[-1]  # Normal | Warning | Fault
            continue
        text = (el.text or "").strip()
        items[di] = "" if text == _UNAVAILABLE else text

    # Status: device availability gates everything, then Execution
    # (dataItemId "MachineState": ACTIVE while a part program runs).
    if items.get("dev_avail", "AVAILABLE") != "AVAILABLE":
        status = "off"
    elif items.get("MachineState") == "ACTIVE":
        status = "run"
    else:
        status = "sb"

    char_all = _to_int(items.get("CharacteristicsAll", ""))
    char_good = _to_int(items.get("CharacteristicsInTolerance", ""))
    char_bad = _to_int(items.get("CharacteristicsOutOfTolerance", ""))
    pass_rate = round(char_good / char_all * 100.0, 1) if char_all > 0 else 0.0

    # Repetition counts: PartCount TARGET / REMAINING. UNAVAILABLE -> None so the
    # dashboard shows "—" instead of a misleading 0 (0 remaining is meaningful).
    planned = items.get("PlannedRepetition", "")
    remaining = items.get("RemainingRepetition", "")

    metrics = {
        "exec": items.get("MachineState", ""),
        "mode": items.get("ControllerMode", ""),
        "funcMode": items.get("FunctionalMode", ""),
        "prog": items.get("MachineControllerProgram") or "—",
        "part": items.get("MachinePart") or "—",
        "serial": items.get("MachinePartSerialNumber", ""),
        "temp": _to_float(items.get("TEMPERATURE", "")),
        "charAll": char_all,
        "charGood": char_good,
        "charBad": char_bad,
        "passRate": pass_rate,
        "plannedRep": _to_int(planned) if planned else None,
        "remainingRep": _to_int(remaining) if remaining else None,
        "startTime": _process_time(items.get("StartMeasurementTime", "")),
        "endTime": _process_time(items.get("EndMeasurementTime", "")),
        "errorText": items.get("ErrorText", ""),
        "condition": condition,
    }

    return {"status": status, "rh": 0.0, "ut": 0.0, "kw": 0.0, "metrics": metrics}
