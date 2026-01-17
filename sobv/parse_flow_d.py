from pathlib import Path
import sqlite3
from datetime import datetime


import sys

import os

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

ALARM_DB = BASE_DIR / "data/03_raw_dumps/database/ALARM/ALARM_64.db"
FLOW_DB  = BASE_DIR / "data/02_app_db/flow.db"


# -------------------------------------------------
# Проверки
# -------------------------------------------------

def ensure_dbs():
    if not ALARM_DB.exists():
        raise RuntimeError(f"❌ ALARM DB не найдена: {ALARM_DB}")
    if not FLOW_DB.exists():
        raise RuntimeError(f"❌ flow.db не найдена: {FLOW_DB}")

    print("БД найдены")
    print(f"  ALARM: {ALARM_DB}")
    print(f"  FLOW : {FLOW_DB}")


# -------------------------------------------------
# ALARM 59 → пары времени (ЭТАЛОН)
# -------------------------------------------------

def load_alarm59_pairs():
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
    return rows


# -------------------------------------------------
# Время
# -------------------------------------------------

def _parse_min(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M")


def _fmt_min(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M")


# -------------------------------------------------
# ФИЛЬТР: ищем volume (ТОЧНО КАК В ЭТАЛОНЕ)
# -------------------------------------------------

def find_volume_between_minutes(flow_cur, t_min: str, r_min: str):
    t0 = _parse_min(t_min)
    t1 = _parse_min(r_min)

    if t1 < t0:
        t0, t1 = t1, t0

    row = flow_cur.execute("""
        SELECT substr(time,1,16), ch2
        FROM flow
        WHERE substr(time,1,16) >= ?
          AND substr(time,1,16) <= ?
          AND ch2 > 0
        ORDER BY substr(time,1,16) ASC
        LIMIT 1
    """, (_fmt_min(t0), _fmt_min(t1))).fetchone()

    return row  # либо (minute, volume), либо None


# -------------------------------------------------
# MIN / MAX (ch0, ch1, ch7)
# -------------------------------------------------

def calc_min_max(flow_cur, t_min: str):
    rows = flow_cur.execute("""
        SELECT ch0, ch1, ch7
        FROM flow
        WHERE substr(time,1,16) <= ?
        ORDER BY time DESC
    """, (t_min,)).fetchall()

    def vals(idx):
        return [r[idx] for r in rows if r[idx] not in (None, 0)]

    return {
        "ch0_min": min(vals(0)) if vals(0) else None,
        "ch0_max": max(vals(0)) if vals(0) else None,
        "ch1_min": min(vals(1)) if vals(1) else None,
        "ch1_max": max(vals(1)) if vals(1) else None,
        "ch7_min": min(vals(2)) if vals(2) else None,
        "ch7_max": max(vals(2)) if vals(2) else None,
    }


# -------------------------------------------------
# MIDDLE (ch3, ch4, ch5, ch6, ch8)
# -------------------------------------------------

def calc_middle(flow_cur, t_min: str):
    row = flow_cur.execute("""
        SELECT ch3, ch4, ch5, ch6, ch8
        FROM flow
        WHERE substr(time,1,16) = ?
        LIMIT 1
    """, (t_min,)).fetchone()

    if not row:
        return dict.fromkeys(["ch3", "ch4", "ch5", "ch6", "ch8"], None)

    return {
        "ch3": row[0],
        "ch4": row[1],
        "ch5": row[2],
        "ch6": row[3],
        "ch8": row[4],
    }


# -------------------------------------------------
# MAIN
# -------------------------------------------------

def run():
    print("=== FLOW STATS FROM ALARM 59 (STRICT, FILTERED) ===")
    ensure_dbs()

    pairs = load_alarm59_pairs()

    flow_conn = sqlite3.connect(FLOW_DB)
    flow_cur = flow_conn.cursor()

    print(f"\nНайдено записей id=59: {len(pairs)}\n")
    print("time (min) | resume_time (min) | ch0_min | ch0_max | ch1_min | ch1_max | ch3 | ch4 | ch5 | ch6 | ch7_min | ch7_max | ch8")
    print("-" * 140)

    count = 0

    try:
        for time_min, resume_min in pairs:
            if not time_min or not resume_min:
                continue

            vol_row = find_volume_between_minutes(flow_cur, time_min, resume_min)
            if not vol_row:
                continue   # ❗ КЛЮЧЕВОЙ ФИЛЬТР

            t_effective, volume = vol_row

            mm = calc_min_max(flow_cur, t_effective)
            mid = calc_middle(flow_cur, t_effective)

            count += 1
            print(
                f"{time_min} | {resume_min} | "
                f"{mm['ch0_min']} | {mm['ch0_max']} | "
                f"{mm['ch1_min']} | {mm['ch1_max']} | "
                f"{mid['ch3']} | {mid['ch4']} | {mid['ch5']} | {mid['ch6']} | "
                f"{mm['ch7_min']} | {mm['ch7_max']} | {mid['ch8']}"
            )

    finally:
        flow_conn.close()

    print(f"\n Итоговых операций: {count}")
    print("=== ГОТОВО ===")


if __name__ == "__main__":
    run()
