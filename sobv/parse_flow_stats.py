# sobv/parse_flow_stats.py
from pathlib import Path
import sqlite3
from datetime import datetime, timedelta

BASE_DIR = Path(__file__).resolve().parent.parent

ALARM_DB = BASE_DIR / "data" / "03_raw_dumps" / "database" / "ALARM" / "ALARM_64.db"
FLOW_DB  = BASE_DIR / "data" / "02_app_db" / "flow.db"


def ensure_dbs():
    if not ALARM_DB.exists():
        raise RuntimeError(f"❌ ALARM_64.db не найдена: {ALARM_DB}")
    if not FLOW_DB.exists():
        raise RuntimeError(f"❌ flow.db не найдена: {FLOW_DB}\nСначала запусти: python3 -m sobv.import_flow")

    print("✓ БД найдены")
    print(f"  ALARM: {ALARM_DB}")
    print(f"  FLOW : {FLOW_DB}")


def load_alarm59_pairs():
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
    return rows


def _parse_min(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M")


def _fmt_min(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M")


def find_volume_between_minutes(flow_cur, t_min: str, r_min: str):
    """
    Ищем в flow между time_min и resume_min:
    - идём по минутам по возрастанию
    - берём первую минуту, где ch2 > 0
    Если нет — None
    """
    t0 = _parse_min(t_min)
    t1 = _parse_min(r_min)

    if t1 < t0:
        t0, t1 = t1, t0  # на всякий (но обычно resume >= time)

    # Берём по минутам ВСЕ строки, где ch2 > 0, и выбираем самую раннюю минуту
    row = flow_cur.execute("""
        SELECT substr(time,1,16) AS tmin, ch2
        FROM flow
        WHERE substr(time,1,16) >= ?
          AND substr(time,1,16) <= ?
          AND ch2 > 0
        ORDER BY substr(time,1,16) ASC
        LIMIT 1
    """, (_fmt_min(t0), _fmt_min(t1))).fetchone()

    if not row:
        return None

    # возвращаем только volume (тебе сейчас нужен именно он)
    return row[1]


def run():
    print("=== FLOW VOLUME BY ALARM 59 (YOUR LOGIC, BETWEEN time->resume) ===")
    ensure_dbs()

    pairs = load_alarm59_pairs()

    print(f"\nНайдено записей id=59: {len(pairs)}")
    print("time (min)       | resume_time (min) | volume")
    print("------------------------------------------------")

    flow_conn = sqlite3.connect(FLOW_DB)
    flow_cur = flow_conn.cursor()

    try:
        for time_min, resume_min in pairs:
            if not time_min or not resume_min:
                continue

            vol = find_volume_between_minutes(flow_cur, time_min, resume_min)
            if vol is None:
                continue

            print(f"{time_min} | {resume_min} | {vol}")

    finally:
        flow_conn.close()

    print("\n=== ГОТОВО ===")


if __name__ == "__main__":
    run()
