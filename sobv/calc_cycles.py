# sobv/calc_cycles.py
"""
calc_cycles.py

ЧИСТЫЙ расчёт циклов по FLOW (flow_data).

Правила:
- старт цикла: ch2 == 0  → ch2 > 0
- конец цикла:  ch2 > 0  → ch2 == 0
- объём цикла: MAX(ch2) внутри цикла
- end_dt: время ПЕРВОГО достижения MAX(ch2)
- cycle_type: ВСЕГДА 'UNKNOWN'

ВАЖНО:
- flow_data — перезаписываемая
- cycles — ПЕРЕЗАПИСЫВАЕМАЯ
"""

from pathlib import Path
import sqlite3

BASE_DIR = Path(__file__).resolve().parent.parent
DB_APP = BASE_DIR / "data" / "02_app_db" / "ballast_app.db"


# -------------------------------------------------
# Вспомогательные
# -------------------------------------------------

def _table_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    cur = conn.cursor()
    rows = cur.execute(f"PRAGMA table_info({table});").fetchall()
    return [r[1] for r in rows]


def _pick_time_column(cols: list[str]) -> str:
    for c in ("ts", "time", "datetime", "dt", "DateTime", "Time"):
        if c in cols:
            return c
    raise RuntimeError(f"Не найдена колонка времени. Колонки: {cols}")


def _norm_to_minute(ts: str) -> str:
    if ts is None:
        return ""
    s = str(ts)
    return s[:16] + ":00" if len(s) >= 16 else s


def _reset_cycles_table(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS cycles (
            cycle_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            cycle_type TEXT NOT NULL,
            start_dt   TEXT NOT NULL,
            end_dt     TEXT NOT NULL,
            volume_m3  REAL NOT NULL
        );
    """)
    conn.commit()

    # ПЕРЕЗАПИСЬ
    cur.execute("DELETE FROM cycles;")
    conn.commit()


# -------------------------------------------------
# ОСНОВНАЯ ФУНКЦИЯ
# -------------------------------------------------

def calc_cycles() -> None:
    print("=== CALC CYCLES (по ch2) ===")
    print(f"Открываю БД: {DB_APP}")

    if not DB_APP.exists():
        raise FileNotFoundError(f"Нет БД приложения: {DB_APP}")

    conn = sqlite3.connect(DB_APP)
    conn.row_factory = sqlite3.Row

    try:
        _reset_cycles_table(conn)

        cols = _table_columns(conn, "flow_data")
        time_col = _pick_time_column(cols)

        cur = conn.cursor()
        total = cur.execute("SELECT COUNT(*) AS n FROM flow_data;").fetchone()["n"]
        print(f"Строк в flow_data: {total}")

        if total == 0:
            print("Нет данных — выходим.")
            return

        rows = cur.execute(
            f"""
            SELECT {time_col} AS t, ch2
            FROM flow_data
            ORDER BY {time_col}
            """
        ).fetchall()

        prev_ch2 = 0.0
        in_cycle = False

        cycle_start_t = None
        max_vol = 0.0
        max_vol_t = None

        found = []

        for r in rows:
            t = r["t"]
            ch2 = r["ch2"] or 0.0

            # старт
            if not in_cycle and prev_ch2 == 0 and ch2 > 0:
                in_cycle = True
                cycle_start_t = t
                max_vol = ch2
                max_vol_t = t

            if in_cycle:
                if ch2 > max_vol:
                    max_vol = ch2
                    max_vol_t = t

                # конец
                if prev_ch2 > 0 and ch2 == 0:
                    found.append((
                        "UNKNOWN",
                        _norm_to_minute(cycle_start_t),
                        _norm_to_minute(max_vol_t),
                        float(max_vol),
                    ))
                    in_cycle = False

            prev_ch2 = ch2

        # незакрытый цикл
        if in_cycle and max_vol > 0:
            found.append((
                "UNKNOWN",
                _norm_to_minute(cycle_start_t),
                _norm_to_minute(max_vol_t),
                float(max_vol),
            ))

        for ctype, sdt, edt, vol in found:
            cur.execute(
                """
                INSERT INTO cycles (cycle_type, start_dt, end_dt, volume_m3)
                VALUES (?, ?, ?, ?)
                """,
                (ctype, sdt, edt, vol),
            )

        conn.commit()

        print()
        print(f"Найдено циклов в данных: {len(found)}")
        print(f"Всего циклов в таблице cycles: {len(found)}")
        print()
        print("Первые циклы:")

        preview = cur.execute("""
            SELECT cycle_id, cycle_type, start_dt, end_dt, volume_m3
            FROM cycles
            ORDER BY cycle_id
            LIMIT 10
        """).fetchall()

        for r in preview:
            print(
                f"  #{r['cycle_id']} {r['cycle_type']}: "
                f"{r['start_dt'][:16]} -> {r['end_dt'][:16]} | vol={int(r['volume_m3'])}"
            )

        print()
        print("=== ГОТОВО ===")

    finally:
        conn.close()


if __name__ == "__main__":
    calc_cycles()
