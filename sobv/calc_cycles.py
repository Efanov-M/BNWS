from __future__ import annotations

import sqlite3
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional
import os

# -------------------------------------------------
# Путь к БД ALARM
# -------------------------------------------------


import sys

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
ALARM_DB = BASE_DIR / "data" / "03_raw_dumps" / "database" / "ALARM" / "ALARM_64.db"

TABLE_NAME = "EventTable"  # используем EventTable


# -------------------------------------------------
# Константы ID
# -------------------------------------------------

ID_BALLASTING = 56      # Прием балласта
ID_DEBALLASTING = 54    # Откачка балласта
ID_STOP = 59            # Стоп процесса

FAULT_IDS = {
    7: "Lamp fault#5",
    8: "Lamp fault#6",
    27: "Differential pressure switch alarm",
}


# -------------------------------------------------
# Утилиты
# -------------------------------------------------

def _dt_min(ts: Optional[str]) -> Optional[datetime]:
    """Парсинг времени до минут"""
    if not ts:
        return None
    return datetime.strptime(ts[:16], "%Y-%m-%d %H:%M")


def _dt_str(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M")


# -------------------------------------------------
# Проверка БД
# -------------------------------------------------

def check_alarm_db() -> None:
    if not ALARM_DB.exists():
        raise FileNotFoundError(f"ALARM DB не найдена: {ALARM_DB}")

    conn = sqlite3.connect(ALARM_DB)
    cur = conn.cursor()

    try:
        cur.execute(f"SELECT 1 FROM {TABLE_NAME} LIMIT 1;")
    except sqlite3.Error as e:
        raise RuntimeError(f"Таблица {TABLE_NAME} недоступна: {e}")
    finally:
        conn.close()


# -------------------------------------------------
# Поиск операций (общая логика)
# -------------------------------------------------

def _parse_operation(
    process_id: int,
    process_name: str,
) -> List[Dict]:
    """
    Универсальный парсер операций по ALARM
    """

    conn = sqlite3.connect(ALARM_DB)
    cur = conn.cursor()

    try:
        # --- ищем все старты ---
        starts = cur.execute(f"""
            SELECT time, ResumeTime
            FROM {TABLE_NAME}
            WHERE id = ?
            ORDER BY time
        """, (process_id,)).fetchall()

        operations = []

        for time_ts, resume_ts in starts:
            start_dt = min(
                filter(None, [_dt_min(time_ts), _dt_min(resume_ts)]),
                default=None
            )

            if not start_dt:
                continue

            # --- ищем ближайший STOP (id=59) ПОСЛЕ старта ---
            stop_row = cur.execute(f"""
                SELECT time, ResumeTime
                FROM {TABLE_NAME}
                WHERE id = ?
                  AND datetime(substr(time,1,16)) > datetime(?)
                ORDER BY time
                LIMIT 1
            """, (ID_STOP, _dt_str(start_dt))).fetchone()

            if not stop_row:
                continue

            stop_dt = max(
                filter(None, [_dt_min(stop_row[0]), _dt_min(stop_row[1])]),
                default=None
            )

            if not stop_dt:
                continue

            # --- ищем ошибки между стартом и стопом ---
            faults_rows = cur.execute(f"""
                SELECT id
                FROM {TABLE_NAME}
                WHERE id IN (7,8,27)
                  AND datetime(substr(time,1,16))
                      BETWEEN datetime(?) AND datetime(?)
            """, (_dt_str(start_dt), _dt_str(stop_dt))).fetchall()

            faults = sorted({FAULT_IDS.get(fid) for (fid,) in faults_rows if fid in FAULT_IDS})

            operations.append({
                "operation": process_name,
                "start": _dt_str(start_dt),
                "end": _dt_str(stop_dt),
                "faults": faults if faults else None,
            })

        return operations

    finally:
        conn.close()


# -------------------------------------------------
# Прием балласта
# -------------------------------------------------

def ballasting() -> List[Dict]:
    return _parse_operation(
        process_id=ID_BALLASTING,
        process_name="Откачка балласта"
    )


# -------------------------------------------------
# Откачка балласта
# -------------------------------------------------

def deballasting() -> List[Dict]:
    return _parse_operation(
        process_id=ID_DEBALLASTING,
        process_name="Прием балласта"
    )


# -------------------------------------------------
# Сбор и сортировка
# -------------------------------------------------

def collect_operations() -> List[Dict]:
    ops = ballasting() + deballasting()
    ops.sort(key=lambda x: x["start"])
    return ops


# -------------------------------------------------
# Точка входа (проверка)
# -------------------------------------------------

def main() -> None:
    check_alarm_db()

    operations = collect_operations()

    print("\n=== ОБНАРУЖЕННЫЕ ОПЕРАЦИИ ===\n")

    for op in operations:
        print(
            f"{op['operation']}: "
            f"{op['start']} -> {op['end']} | "
            f"Ошибки: {op['faults'] or 'NONE'}"
        )


if __name__ == "__main__":
    main()
