# sobv/parse_flow_stats.py
from __future__ import annotations

from pathlib import Path
import sqlite3
from datetime import datetime, timedelta
from typing import List, Optional, Tuple



import sys
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

import os

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

ALARM_DB = BASE_DIR / "data" / "03_raw_dumps" / "database" / "ALARM" / "ALARM_64.db"
FLOW_DB  = BASE_DIR / "data" / "02_app_db" / "flow.db"

SHIFT = timedelta(minutes=5)


def ensure_dbs() -> None:
    if not ALARM_DB.exists():
        raise RuntimeError(f"ALARM_64.db не найдена: {ALARM_DB}")
    if not FLOW_DB.exists():
        raise RuntimeError(
            f"flow.db не найдена: {FLOW_DB}\n"
            f"Сначала запусти: python3 -m sobv.import_flow"
        )

    print("БД найдены")
    print(f"  ALARM: {ALARM_DB}")
    print(f"  FLOW : {FLOW_DB}")


def load_alarm59_pairs() -> List[Tuple[str, str]]:
    """
    Пары для id=59: time(min) и resume_time(min)
    Обрезаем до минут без округления.
    """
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

    # оставляем только валидные пары
    out: List[Tuple[str, str]] = []
    for t, r in rows:
        if t and r:
            out.append((t, r))
    return out


def _parse_min(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M")


def _fmt_min(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M")


def _get_ch2_at_exact_min(flow_cur, t_min: str) -> Optional[float]:
    """
    Берём ch2 ровно на минуте t_min (YYYY-MM-DD HH:MM).
    Возвращаем число если >0, иначе None.
    """
    row = flow_cur.execute("""
        SELECT ch2
        FROM flow
        WHERE substr(time,1,16) = ?
        LIMIT 1
    """, (t_min,)).fetchone()

    if not row:
        return None

    v = row[0]
    try:
        v = float(v) if v is not None else None
    except Exception:
        return None

    if v is None or v <= 0:
        return None

    return v


def _find_max_ch2_in_range(flow_cur, a_min: str, b_min: str) -> Optional[Tuple[str, float]]:
    """
    В диапазоне минут [a_min..b_min] ищем строку с МАКСИМАЛЬНЫМ ch2.
    Возвращаем (minute_str, ch2) или None.
    """
    row = flow_cur.execute("""
        SELECT substr(time,1,16) AS tmin, ch2
        FROM flow
        WHERE substr(time,1,16) >= ?
          AND substr(time,1,16) <= ?
          AND ch2 IS NOT NULL
        ORDER BY CAST(ch2 AS REAL) DESC, substr(time,1,16) DESC
        LIMIT 1
    """, (a_min, b_min)).fetchone()

    if not row:
        return None

    tmin, ch2 = row
    try:
        ch2f = float(ch2)
    except Exception:
        return None

    if ch2f <= 0:
        return None

    return (tmin, ch2f)


from datetime import datetime, timedelta


def _to_dt(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M")


def _to_str(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M")


def find_volume(flow_cur, time_min, resume_min):
    """
    ЛОГИКА:

    1. time_min  -> -2 минуты
    2. resume_min -> +2 минуты
    3. В этом диапазоне ищем MAX(ch2)
    4. Если нашли — возвращаем volume и flow_time
    """

    t_start = _to_dt(time_min) - timedelta(minutes=2)
    t_end   = _to_dt(resume_min) + timedelta(minutes=2)

    rows = flow_cur.execute("""
        SELECT substr(time,1,16), ch2
        FROM flow
        WHERE substr(time,1,16) >= ?
          AND substr(time,1,16) <= ?
          AND ch2 IS NOT NULL
        ORDER BY CAST(ch2 AS REAL) DESC
    """, (_to_str(t_start), _to_str(t_end))).fetchall()

    for t, ch2 in rows:
        try:
            ch2 = float(ch2)
        except Exception:
            continue

        if ch2 > 0:
            return {
                "time_min": time_min,
                "resume_min": resume_min,
                "volume": ch2,
                "flow_time": t
            }

    return None


def run() -> None:
    print("=== FLOW VOLUME BY ALARM 59 (STABLE) ===")
    ensure_dbs()

    pairs = load_alarm59_pairs()

    print(f"\nНайдено записей id=59: {len(pairs)}")
    print("time (min)       | resume_time (min) | volume")
    print("------------------------------------------------")

    flow_conn = sqlite3.connect(FLOW_DB)
    flow_cur = flow_conn.cursor()

    count = 0
    try:
        for time_min, resume_min in pairs:
            res = find_volume(flow_cur, time_min, resume_min)
            if not res:
                continue

            vol = res["volume"]
            count += 1
            print(f"{time_min} | {resume_min} | {vol}")

    finally:
        flow_conn.close()

    print(f"\n Итоговых операций: {count}")
    print("=== ГОТОВО ===")


if __name__ == "__main__":
    run()
