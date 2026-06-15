"""Dummy-data collector for the Auto Packaging Machine — its own process.

Run: python -m collector.mock.packaging
"""
from collector.mock.engine import main

if __name__ == "__main__":
    main("packaging")
