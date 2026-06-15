"""Dummy-data collector for the GUT Feeler GV-403 — its own process.

Run: python -m collector.mock.gut_feeler
"""
from collector.mock.engine import main

if __name__ == "__main__":
    main("gut-feeler")
