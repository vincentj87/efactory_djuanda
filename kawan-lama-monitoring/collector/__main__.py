"""
Run the collector. ONE process, ONE database pool, real/mock chosen per machine.

  python -m collector                  # use .env (COLLECTOR_MODE + COLLECTOR_REAL/MOCK/OFF)
  python -m collector --list           # show what would run, then exit (no DB needed)
  python -m collector --mode real      # default everything to real
  python -m collector --real gut-feeler,mitutoyo-cmm   # these real, the rest stay default
  python -m collector --mock pudu-amr                   # force one back to dummy
  python -m collector --only mazak-vcn530               # run just one machine (debugging)

See collector/README.md for the full guide.
"""
from __future__ import annotations

import argparse

from dotenv import load_dotenv

from collector.config import resolve_modes
from collector.gate import run_gate
from collector.machines import load_machines
from collector.runner import run


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m collector",
        description="Machine data collector — one process, one DB pool.",
    )
    p.add_argument("--mode", choices=["mock", "real"],
                   help="default data mode for ALL machines (default: mock, or COLLECTOR_MODE)")
    p.add_argument("--real", metavar="SLUGS", help="comma-separated slugs to force REAL")
    p.add_argument("--mock", metavar="SLUGS", help="comma-separated slugs to force MOCK")
    p.add_argument("--only", metavar="SLUGS", help="run ONLY these slugs (everything else off)")
    p.add_argument("--list", action="store_true", help="print the plan and exit")
    return p.parse_args()


def main() -> None:
    args = _parse_args()
    load_dotenv()  # so --list reflects .env; run() loads it again for the real run

    if args.list:
        modes = resolve_modes(
            [m.slug for m in load_machines()],
            cli_mode=args.mode, cli_real=args.real, cli_mock=args.mock, cli_only=args.only,
        )
        width = max((len(s) for s in modes), default=0)
        print("plan (slug -> mode):")
        for slug, mode in modes.items():
            print(f"  {slug.ljust(width)}  {mode}")
        return

    run(run_gate(
        cli_mode=args.mode, cli_real=args.real, cli_mock=args.mock, cli_only=args.only,
    ))


if __name__ == "__main__":
    main()
