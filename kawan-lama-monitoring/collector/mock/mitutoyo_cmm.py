"""Dummy-data collector for the Mitutoyo Crysta-Apex S CMM — its own process.

Run: python -m collector.mock.mitutoyo_cmm

Auto-disables when a real MTConnect agent is configured (see engine), so it
never competes with collector.real.mitutoyo_cmm.
"""
from collector.mock.engine import main

if __name__ == "__main__":
    main("mitutoyo-cmm")
