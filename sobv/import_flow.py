from pathlib import Path
import sqlite3
import csv
import sys


BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "03_raw_dumps" / "database" / "Flow"
OUT_DB = BASE_DIR / "data" / "02_app_db" / "flow.db"


def find_first_table(conn: sqlite3.Connection) -> str:
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;")
    row = cur.fetchone()
    if not row:
        raise RuntimeError("В DB нет таблиц")
    return row[0]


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
    """)
    conn.commit()


def import_from_db(db_path: Path, conn: sqlite3.Connection):
    print(f"Источник: DB → {db_path.name}")
    src = sqlite3.connect(db_path)
    try:
        table = find_first_table(src)
        rows = src.execute(f"SELECT * FROM {table} ORDER BY 1;").fetchall()
        if not rows:
            print("DB пустая")
            return

        recreate_schema(conn)
        cur = conn.cursor()
        for r in rows:
            cur.execute(
                "INSERT INTO flow VALUES (?,?,?,?,?,?,?,?,?,?)",
                r[:10]
            )
        conn.commit()
        print(f"Импортировано строк: {len(rows)}")

    finally:
        src.close()


def import_from_csv(csv_path: Path, conn: sqlite3.Connection):
    print(f"Источник: CSV → {csv_path.name}")
    recreate_schema(conn)
    cur = conn.cursor()

    with csv_path.open(newline='', encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            if not row or not row[0][:4].isdigit():
                continue
            values = row[:10]
            values += [None] * (10 - len(values))
            cur.execute(
                "INSERT INTO flow VALUES (?,?,?,?,?,?,?,?,?,?)",
                values
            )

    conn.commit()
    print("Импорт из CSV завершён")


def import_flow():
    print("=== IMPORT FLOW ===")
    OUT_DB.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(OUT_DB)

    try:
        db_files = list(RAW_DIR.glob("*.db"))
        csv_files = list(RAW_DIR.glob("*.csv"))

        if db_files:
            try:
                import_from_db(db_files[0], conn)
                return
            except Exception as e:
                print(f"DB не удалось использовать: {e}")

        if csv_files:
            import_from_csv(csv_files[0], conn)
            return

        raise FileNotFoundError("Нет ни DB, ни CSV для FLOW")

    finally:
        conn.close()
        print("=== ГОТОВО ===")


if __name__ == "__main__":
    import_flow()
