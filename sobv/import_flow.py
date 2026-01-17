from pathlib import Path
import sqlite3


import sys

import os

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

RAW_FLOW_DB = BASE_DIR / "data/03_raw_dumps/database/Flow/Flow_1.db"
OUT_DB = BASE_DIR / "data/02_app_db/flow.db"


def recreate_schema(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.executescript("""
        DROP TABLE IF EXISTS flow;
        CREATE TABLE flow (
            time TEXT,
            ch0 REAL,
            ch1 REAL,
            ch2 REAL,
            ch3 REAL,
            ch4 REAL,
            ch5 REAL,
            ch6 REAL,
            ch7 REAL,
            ch8 REAL
        );
        CREATE INDEX IF NOT EXISTS idx_flow_time ON flow(time);
    """)
    conn.commit()


def list_day_tables(conn: sqlite3.Connection):
    cur = conn.cursor()
    rows = cur.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type='table'
          AND name GLOB '2025-*'
        ORDER BY name;
    """).fetchall()
    return [r[0] for r in rows]


def import_flow():
    print("=== IMPORT FLOW (MERGE ALL DAYS) ===")

    if not RAW_FLOW_DB.exists():
        raise FileNotFoundError(f"Нет Flow DB: {RAW_FLOW_DB}")

    OUT_DB.parent.mkdir(parents=True, exist_ok=True)

    src = sqlite3.connect(RAW_FLOW_DB)
    dst = sqlite3.connect(OUT_DB)

    try:
        recreate_schema(dst)
        dst_cur = dst.cursor()

        day_tables = list_day_tables(src)
        print(f"Найдено таблиц дней: {len(day_tables)}")

        total = 0
        for table in day_tables:
            rows = src.execute(f"""
                SELECT time, ch0, ch1, ch2, ch3, ch4, ch5, ch6, ch7, ch8
                FROM "{table}"
                ORDER BY time
            """).fetchall()

            if not rows:
                continue

            for r in rows:
                dst_cur.execute(
                    "INSERT INTO flow VALUES (?,?,?,?,?,?,?,?,?,?)",
                    r
                )

            total += len(rows)
            print(f"  {table}: {len(rows)} строк")

        dst.commit()
        print(f"✓ Всего импортировано строк: {total}")

    finally:
        src.close()
        dst.close()

    print("=== ГОТОВО ===")


if __name__ == "__main__":
    import_flow()
