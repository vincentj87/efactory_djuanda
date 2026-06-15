"""
LEGACY combined collector — runs the CMM + energy (+ all 9 mocks when
USE_MOCK=1) in a single process. Kept for backward compatibility.

There is NO per-machine isolation here: one failing task can bring the whole
process down. Prefer the per-machine programs in collector/real/ and
collector/mock/ (one OS process per machine) — see collector/COLLECTORS.md.
"""
import asyncio
import logging
import os

from dotenv import load_dotenv

load_dotenv()

from collector.adapters.mock_energy import poll_energy
from collector.adapters.mtconnect import poll_cmm

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


async def main() -> None:
    tasks = [poll_cmm(), poll_energy()]
    if os.getenv("USE_MOCK", "0") == "1":
        from collector.adapters.mock_writer import poll_mock
        tasks.append(poll_mock())
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())
