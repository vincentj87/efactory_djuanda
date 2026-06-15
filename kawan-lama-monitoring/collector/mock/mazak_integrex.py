"""Dummy-data collector for the Mazak Integrex i-200S — its own process.

Run: python -m collector.mock.mazak_integrex
"""
from collector.mock.engine import main

if __name__ == "__main__":
    main("mazak-integrex")
