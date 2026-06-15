"""
Upsert the 9 machines from machines.seed.json into efactory.machines.
Run once after applying schema.sql:
  python db/seed.py
"""
import asyncio
import json
import os
from pathlib import Path

import asyncpg
from dotenv import load_dotenv

load_dotenv()

SEED_FILE = Path(__file__).parent.parent.parent / "design_handoff_machine_monitoring" / "machines.seed.json"


async def seed() -> None:
    data = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    conn = await asyncpg.connect(os.environ["DATABASE_URL"])
    try:
        for m in data["machines"]:
            await conn.execute(
                """
                INSERT INTO efactory.machines (slug, name, type, kind, zone, vendor, source, config)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8::jsonb)
                ON CONFLICT (slug) DO UPDATE SET
                    name   = EXCLUDED.name,
                    type   = EXCLUDED.type,
                    kind   = EXCLUDED.kind,
                    zone   = EXCLUDED.zone,
                    vendor = EXCLUDED.vendor,
                    source = EXCLUDED.source,
                    config = EXCLUDED.config
                """,
                m["slug"], m["name"], m["type"], m["kind"],
                m.get("zone"), m.get("vendor"), m.get("source", "external"),
                json.dumps(m.get("config", {})),
            )
        print(f"Seeded {len(data['machines'])} machines OK.")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(seed())
