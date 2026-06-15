"""Dummy-data collector for the FANUC Robot Cell — its own process.

Run: python -m collector.mock.fanuc_robot
"""
from collector.mock.engine import main

if __name__ == "__main__":
    main("fanuc-robot")
