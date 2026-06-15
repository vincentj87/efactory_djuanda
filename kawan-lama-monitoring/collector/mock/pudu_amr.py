"""Dummy-data collector for the PUDU AMR T300 — its own process.

Run: python -m collector.mock.pudu_amr
"""
from collector.mock.engine import main

if __name__ == "__main__":
    main("pudu-amr")
