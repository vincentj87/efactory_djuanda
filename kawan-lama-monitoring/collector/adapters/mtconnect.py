"""
MTConnect poller for the Mitutoyo Crysta-Apex S CMM.

Polls <CMM_MTCONNECT_URL>/current on each tick and writes to:
  efactory.machine_status, efactory.telemetry, efactory.production_counts
  public.loggingtable_mitutoyo_cmm (native logger format, one row per poll)

parse_mtconnect() maps the agent's <MTConnectStreams> /current response
(captured example: adapters/sample_mtconnect.xml) one-to-one onto the
CmmMetrics shape in DATA_CONTRACT §4 — only data items the agent actually
publishes: execution, controller/functional mode, program, part, serial,
temperature, characteristic counts and measurement process times.
"""
import asyncio
import logging
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import httpx

from collector.db import (
    get_machine_id,
    write_cmm_logging,
    write_counts,
    write_machine_status,
    write_telemetry,
)

log = logging.getLogger(__name__)

_SAMPLE_XML = Path(__file__).parent / "sample_mtconnect.xml"

# Placeholder host shipped in .env.example — means "no real CMM agent configured".
_PLACEHOLDER_HOSTS = ("CMM_AGENT_HOST",)
# When the agent is down we back off to this interval (ms) instead of hammering DNS.
_UNREACHABLE_RETRY_MS = 15_000

_UNAVAILABLE = "UNAVAILABLE"
# The agent reports unset ProcessTime observations as the Unix epoch.
_EPOCH_PREFIX = "1970-01-01"

_EMPTY_METRICS = {
    "exec": "", "mode": "", "funcMode": "",
    "prog": "—", "part": "—", "serial": "",
    "temp": 0.0,
    "charAll": 0, "charGood": 0, "charBad": 0, "passRate": 0.0,
    "startTime": "", "endTime": "",
    "errorText": "", "condition": "",
}


def _cmm_configured(url: str) -> bool:
    """False when the CMM URL is still the unconfigured placeholder."""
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
        "startTime": _process_time(items.get("StartMeasurementTime", "")),
        "endTime": _process_time(items.get("EndMeasurementTime", "")),
        "errorText": items.get("ErrorText", ""),
        "condition": condition,
    }

    return {"status": status, "rh": 0.0, "ut": 0.0, "kw": 0.0, "metrics": metrics}


async def poll_cmm() -> None:
    url = os.getenv("CMM_MTCONNECT_URL", "http://CMM_AGENT_HOST:5000")
    poll_ms = int(os.getenv("CMM_POLL_MS", "1000"))

    # Allow explicitly turning the CMM collector off, and auto-disable when the
    # URL is still the unconfigured placeholder (e.g. mock/demo runs). Either way
    # we exit cleanly with a single log line instead of warning on every tick.
    if os.getenv("CMM_ENABLED", "1") == "0":
        log.info("CMM collector disabled via CMM_ENABLED=0")
        return
    if not _cmm_configured(url):
        log.info("CMM MTConnect URL not configured (%s) — CMM collector disabled", url)
        return

    machine_id = await get_machine_id("mitutoyo-cmm")
    if machine_id is None:
        log.error("mitutoyo-cmm not in machines table — CMM collector aborted")
        return

    reachable: bool | None = None  # None = unknown; tracks state for one-shot logging
    last_counts: tuple[int, int] | None = None  # last (good, bad) written to production_counts

    async with httpx.AsyncClient(timeout=5) as client:
        while True:
            try:
                resp = await client.get(f"{url}/current")
                resp.raise_for_status()
                parsed = parse_mtconnect(resp.text)
            except Exception as exc:
                if reachable is not False:
                    log.warning(
                        "CMM unreachable (%s) — retrying every %ds, further errors suppressed until it recovers",
                        exc, _UNREACHABLE_RETRY_MS // 1000,
                    )
                    reachable = False
                await asyncio.sleep(_UNREACHABLE_RETRY_MS / 1000)
                continue

            if reachable is not True:
                log.info("CMM reachable at %s — collecting", url)
                reachable = True

            status = parsed.get("status", "sb")
            metrics = parsed.get("metrics", {})

            await write_machine_status(machine_id, status)
            await write_telemetry(machine_id, {
                "rh":  parsed.get("rh", 0.0),
                "ut":  parsed.get("ut", 0.0),
                "kw":  parsed.get("kw", 0.0),
                "metrics": metrics,
            })

            # Native logger row (public.loggingtable_mitutoyo_cmm) — one sample
            # per poll, one column per MTConnect data item.
            await write_cmm_logging(
                "mitutoyo-cmm",
                execution=str(metrics.get("exec", "")),
                mode=str(metrics.get("mode", "")),
                func_mode=str(metrics.get("funcMode", "")),
                program=str(metrics.get("prog", "")),
                part=str(metrics.get("part", "")),
                serial=str(metrics.get("serial", "")),
                temperature=float(metrics.get("temp", 0.0) or 0.0),
                char_all=int(metrics.get("charAll", 0) or 0),
                char_good=int(metrics.get("charGood", 0) or 0),
                char_bad=int(metrics.get("charBad", 0) or 0),
                pass_rate=float(metrics.get("passRate", 0.0) or 0.0),
                start_time=str(metrics.get("startTime", "")),
                end_time=str(metrics.get("endTime", "")),
                error=str(metrics.get("errorText", "")),
            )

            # Normalized OK/NG stream (production_counts): characteristics in /
            # out of tolerance for the current part — the only pass/fail data
            # the agent publishes.
            good = int(metrics.get("charGood", 0) or 0)
            bad = int(metrics.get("charBad", 0) or 0)
            if (good or bad) and (good, bad) != last_counts:
                await write_counts(
                    machine_id, good, bad,
                    str(metrics.get("part", "")), str(metrics.get("prog", "")),
                )
                last_counts = (good, bad)

            log.debug("CMM tick: status=%s chars=%d/%d", status,
                      int(metrics.get("charGood", 0) or 0),
                      int(metrics.get("charAll", 0) or 0))
            await asyncio.sleep(poll_ms / 1000)
