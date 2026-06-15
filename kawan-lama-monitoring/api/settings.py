"""Server-owned UI settings (theme + sidebar) shared across every client.

The dashboard is viewed from several origins/devices (localhost, the LAN IP,
multiple displays). Browser ``localStorage`` is per-origin and cannot be shared,
so the source of truth for theme/sidebar lives here on the server and is pushed
to all clients over the WebSocket. Toggling on any screen updates them all.

State is persisted to a small JSON file so it survives an API restart / reboot.
"""

import json
import logging
from pathlib import Path

log = logging.getLogger(__name__)

_FILE = Path(__file__).with_name("ui_settings.json")
_DEFAULT: dict = {"theme": "dark", "sidebar": {"collapsed": False, "auto": False}}
_state: dict = json.loads(json.dumps(_DEFAULT))  # deep copy of defaults


def load() -> None:
    """Load persisted settings at startup, merging over defaults."""
    global _state
    try:
        if _FILE.exists():
            data = json.loads(_FILE.read_text(encoding="utf-8"))
            merged = json.loads(json.dumps(_DEFAULT))
            if isinstance(data, dict):
                if data.get("theme") in ("dark", "light"):
                    merged["theme"] = data["theme"]
                sb = data.get("sidebar")
                if isinstance(sb, dict):
                    merged["sidebar"]["collapsed"] = bool(sb.get("collapsed", False))
                    merged["sidebar"]["auto"] = bool(sb.get("auto", False))
            _state = merged
            log.info("UI settings loaded: %s", _state)
    except Exception:
        log.exception("failed to load UI settings; using defaults")


def get() -> dict:
    return _state


def apply_patch(patch: dict) -> dict:
    """Merge a partial settings patch into state, persist it, return new state.

    Only known fields with valid values are accepted, so a malformed client
    message can never corrupt the shared state.
    """
    if not isinstance(patch, dict):
        return _state
    if patch.get("theme") in ("dark", "light"):
        _state["theme"] = patch["theme"]
    sb = patch.get("sidebar")
    if isinstance(sb, dict):
        if "collapsed" in sb:
            _state["sidebar"]["collapsed"] = bool(sb["collapsed"])
        if "auto" in sb:
            _state["sidebar"]["auto"] = bool(sb["auto"])
    try:
        _FILE.write_text(json.dumps(_state), encoding="utf-8")
    except Exception:
        log.exception("failed to persist UI settings")
    return _state
