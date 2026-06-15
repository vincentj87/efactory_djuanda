"""Dummy-data collector for the TRUMPF TruBend 5170 — its own process.

Run: python -m collector.mock.trubend
"""
from collector.mock.engine import main

if __name__ == "__main__":
    main("trubend")
