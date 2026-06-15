"""Dummy-data collector for the Mazak VCN-530C — its own process.

Run: python -m collector.mock.mazak_vcn530
"""
from collector.mock.engine import main

if __name__ == "__main__":
    main("mazak-vcn530")
