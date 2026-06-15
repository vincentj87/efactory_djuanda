"""Dummy-data collector for the Panasonic Welding Cell — its own process.

Run: python -m collector.mock.panasonic_weld
"""
from collector.mock.engine import main

if __name__ == "__main__":
    main("panasonic-weld")
