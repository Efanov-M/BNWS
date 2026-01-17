from pathlib import Path
import sqlite3
import csv
import sys

import os

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

RAW_DIR = BASE_DIR / "data" / "03_raw_dumps" / "database" / "Cycle"
OUT_DB = BASE_DIR / "data" / "02_app_db" / "cycle.db"


def recreate_schema(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.executescript("""
        DROP TABLE IF EXISTS cycle;
        CREATE TABLE cycle (
            time TEXT,
            value REAL
        );
    """)
    conn.commit()


def import_from_csv(csv_path: Path, conn: sqlite3.Connection):
    print(f"Источник: CSV → {csv_path.name}")
    recreate_schema(conn)
    cur = conn.cursor()

    with csv_path.open(newline='', encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row or not row[0][:4].isdigit():
                continue
            cur.execute("INSERT INTO cycle VALUES (?,?)", row[:2])

    conn.commit()
    print("Импорт из CSV завершён")


def import_cycle():
    print("=== IMPORT CYCLE ===")
    OUT_DB.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(OUT_DB)

    try:
        csv_files = list(RAW_DIR.glob("*.csv"))
        if not csv_files:
            raise FileNotFoundError("CSV для Cycle не найден")

        import_from_csv(csv_files[0], conn)

    finally:
        conn.close()
        print("=== ГОТОВО ===")


if __name__ == "__main__":
    import_cycle()
