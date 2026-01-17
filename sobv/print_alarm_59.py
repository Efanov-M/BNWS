from pathlib import Path
import sqlite3

import sys

import os

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
ALARM_DB = BASE_DIR / "data" / "03_raw_dumps" / "database" / "ALARM" / "ALARM_64.db"


def print_alarm_59():
    if not ALARM_DB.exists():
        raise RuntimeError(f"БД не найдена: {ALARM_DB}")

    print(f"✓ Используется БД: {ALARM_DB}")

    conn = sqlite3.connect(ALARM_DB)
    cur = conn.cursor()

    rows = cur.execute("""
        SELECT
            substr(time, 1, 16)       AS time_min,
            substr(ResumeTime, 1, 16) AS resume_min
        FROM EventTable
        WHERE id = 59
        ORDER BY time
    """).fetchall()

    conn.close()

    print("\nНайдено записей:", len(rows))
    print("time (min)       | resume_time (min)")
    print("-------------------------------------")

    for t, r in rows:
        print(f"{t} | {r if r else 'NONE'}")


if __name__ == "__main__":
    print_alarm_59()
