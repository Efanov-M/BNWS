from pathlib import Path
import sqlite3
import csv
from datetime import datetime

# -------------------------------------------------
# Пути
# -------------------------------------------------

import sys
import os

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "03_raw_dumps" / "database" / "ALARM"
APP_DB = BASE_DIR / "data" / "02_app_db" / "alarms.db"


# -------------------------------------------------
# Инициализация БД
# -------------------------------------------------
def init_db(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS alarms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            time TEXT NOT NULL,
            groupnum INTEGER,
            level INTEGER,
            message TEXT,
            created_at TEXT NOT NULL
        );
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_alarms_time ON alarms(time);")
    conn.commit()


# -------------------------------------------------
# Поиск источника
# -------------------------------------------------
def find_source():
    if not RAW_DIR.exists():
        raise FileNotFoundError(f"Нет папки ALARM: {RAW_DIR}")

    db_files = list(RAW_DIR.glob("*.db"))
    if db_files:
        return "db", db_files[0]

    csv_files = list(RAW_DIR.glob("*.csv"))
    if csv_files:
        return "csv", csv_files[0]

    raise FileNotFoundError("Нет ни *.db, ни *.csv в папке ALARM")


# -------------------------------------------------
# Последнее время
# -------------------------------------------------
def get_last_time(cur):
    cur.execute("SELECT MAX(time) FROM alarms;")
    row = cur.fetchone()
    return row[0] if row and row[0] else None


# -------------------------------------------------
# Импорт из DB
# -------------------------------------------------
def import_from_db(src_db: Path, dst_conn: sqlite3.Connection):
    src = sqlite3.connect(src_db)
    src_cur = src.cursor()
    dst_cur = dst_conn.cursor()

    last_time = get_last_time(dst_cur)

    query = """
        SELECT time, groupnum, level, watch
        FROM RtmEvtTab
    """
    params = ()

    if last_time:
        query += " WHERE time > ?"
        params = (last_time,)

    query += " ORDER BY time;"

    rows = src_cur.execute(query, params).fetchall()

    for r in rows:
        dst_cur.execute("""
            INSERT INTO alarms (time, groupnum, level, message, created_at)
            VALUES (?, ?, ?, ?, ?);
        """, (
            r[0],
            r[1],
            r[2],
            r[3],
            datetime.now().isoformat(timespec="seconds")
        ))

    dst_conn.commit()
    src.close()

    print(f"Импорт из DB завершён. Добавлено: {len(rows)}")


# -------------------------------------------------
# Импорт из CSV
# -------------------------------------------------
def import_from_csv(csv_file: Path, dst_conn: sqlite3.Connection):
    dst_cur = dst_conn.cursor()
    last_time = get_last_time(dst_cur)
    added = 0

    with csv_file.open("r", encoding="utf-8", errors="ignore") as f:
        reader = csv.reader(f, delimiter=";")
        for row in reader:
            if len(row) < 6:
                continue

            time = row[0].strip()
            if last_time and time <= last_time:
                continue

            dst_cur.execute("""
                INSERT INTO alarms (time, groupnum, level, message, created_at)
                VALUES (?, ?, ?, ?, ?);
            """, (
                time,
                int(row[2]),
                int(row[3]),
                row[5],
                datetime.now().isoformat(timespec="seconds")
            ))
            added += 1

    dst_conn.commit()
    print(f"Импорт из CSV завершён. Добавлено: {added}")


# -------------------------------------------------
# Основная функция
# -------------------------------------------------
def import_alarms():
    print("=== IMPORT ALARMS ===")

    src_type, src_path = find_source()
    print(f"Источник: {src_type.upper()} → {src_path.name}")

    APP_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(APP_DB)

    try:
        init_db(conn)

        if src_type == "db":
            import_from_db(src_path, conn)
        else:
            import_from_csv(src_path, conn)

    finally:
        conn.close()

    print("=== ГОТОВО ===")


# -------------------------------------------------
if __name__ == "__main__":
    import_alarms()
