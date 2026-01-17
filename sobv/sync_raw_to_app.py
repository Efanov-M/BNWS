from __future__ import annotations

import sys
import sqlite3
import subprocess
from pathlib import Path
from datetime import datetime


# -------------------------------------------------
# Пути проекта
# -------------------------------------------------

import os

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

RAW_DIR = DATA_DIR / "03_raw_dumps"
RAW_DB_DIR = RAW_DIR / "database"

APP_DB_DIR = DATA_DIR / "02_app_db"
APP_DB = APP_DB_DIR / "ballast_app.db"


# -------------------------------------------------
# Утилиты
# -------------------------------------------------

def run_module_capture(mod: str) -> str:
    """
    Запускает модуль, печатает его stdout "как есть" и возвращает stdout текстом.
    """
    print(f"▶ Запуск {mod}")
    p = subprocess.run(
        [sys.executable, "-m", mod],
        check=True,
        capture_output=True,
        text=True,
    )
    if p.stdout:
        print(p.stdout.rstrip())
    if p.stderr:
        # stderr не считаем фатальным, но показываем
        print(p.stderr.rstrip())
    return p.stdout or ""


def die(msg: str) -> None:
    print(f"❌ {msg}")
    sys.exit(1)


def parse_dt_min(s: str) -> datetime:
    # формат: "YYYY-MM-DD HH:MM"
    return datetime.strptime(s.strip(), "%Y-%m-%d %H:%M")


# -------------------------------------------------
# Проверка raw-выгрузки
# -------------------------------------------------

def check_raw_structure() -> None:
    if not RAW_DIR.exists():
        die(
            "Папка 03_raw_dumps отсутствует.\n"
            "Создайте её и положите туда raw-выгрузку."
        )

    if not RAW_DB_DIR.exists():
        die(
            "В 03_raw_dumps нет папки database.\n"
            "Ожидаем структуру: 03_raw_dumps/database/..."
        )

    required = {
        RAW_DB_DIR / "ALARM" / "ALARM_64.db",
        RAW_DB_DIR / "Cycle" / "Cycle_2.db",
        RAW_DB_DIR / "Flow" / "Flow_1.db",
    }

    missing = [str(p) for p in required if not p.exists()]

    if missing:
        die(
            "Отсутствуют необходимые файлы raw-выгрузки:\n"
            + "\n".join(missing)
        )

    print(" Raw-выгрузка найдена и валидна")


# -------------------------------------------------
# Создание БД приложения
# -------------------------------------------------

def init_app_db() -> None:
    APP_DB_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(APP_DB)
    cur = conn.cursor()

    try:
        # ❗ ВАЖНО: пересоздаём таблицу
        cur.executescript("""


        CREATE TABLE IF NOT EXISTS work_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            location TEXT,

            process_type TEXT NOT NULL,
            start_operation TEXT NOT NULL,
            stop_operation  TEXT NOT NULL,
            notes TEXT,

            volume_m3 REAL,

            ch0_min REAL,
            ch0_max REAL,
            ch1_avg REAL,
            ch3_avg REAL,
            ch4_avg REAL,
            ch5_avg REAL,
            ch6_avg REAL,
            ch7_min REAL,
            ch7_max REAL,
            ch8_avg REAL,

            ch00 REAL,
            ch11 REAL,
            ch22 REAL,
            ch33 REAL
        );
        """)
        conn.commit()

        print(f" БД приложения пересоздана: {APP_DB}")

    finally:
        conn.close()


# -------------------------------------------------
# Парсинг вывода sobv.calc_cycles
# -------------------------------------------------
# Пример строки:
# Прием балласта: 2025-11-04 19:13 -> 2025-11-04 22:31 | Ошибки: ['Lamp fault#5', ...]
# Откачка балласта: 2025-11-16 22:23 -> 2025-11-17 02:05 | Ошибки: [...]
# -------------------------------------------------

def parse_calc_cycles_output(text: str) -> list[dict]:
    ops: list[dict] = []
    for line in (text or "").splitlines():
        line = line.strip()
        if "->" not in line or ":" not in line:
            continue
        if "Прием балласта:" not in line and "Откачка балласта:" not in line:
            continue

        # process_type
        if line.startswith("Прием балласта:"):
            ptype = "Прием балласта"
            rest = line[len("Прием балласта:"):].strip()
        elif line.startswith("Откачка балласта:"):
            ptype = "Откачка балласта"
            rest = line[len("Откачка балласта:"):].strip()
        else:
            continue

        # split "start -> stop | ..."
        if "|" in rest:
            left, right = rest.split("|", 1)
            right = right.strip()
        else:
            left, right = rest, ""

        if "->" not in left:
            continue

        start_s, stop_s = [x.strip() for x in left.split("->", 1)]

        # берём до минут (обрезка)
        start_min = start_s[:16]
        stop_min = stop_s[:16]

        notes = ""
        # right: "Ошибки: [...]"
        if "Ошибки:" in right:
            notes = right.split("Ошибки:", 1)[1].strip()

        ops.append({
            "process_type": ptype,
            "start_operation": start_min,
            "stop_operation": stop_min,   # это и есть resume_time(min)
            "notes": notes,
        })

    return ops


# -------------------------------------------------
# Парсинг sobv.parse_flow_stats (volume)
# -------------------------------------------------
# Вывод:
# 2025-11-04 22:25 | 2025-11-04 22:31 | 2036.0
# -------------------------------------------------

def parse_flow_volume_output(text: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if "|" not in line:
            continue
        # пропускаем шапки
        if line.startswith("time (min)") or line.startswith("-") or "Найдено" in line or "===" in line:
            continue

        parts = [p.strip() for p in line.split("|")]
        if len(parts) != 3:
            continue

        time_min, resume_min, vol_s = parts
        if not time_min or not resume_min:
            continue
        if vol_s.upper() == "NONE":
            continue

        try:
            volume = float(vol_s)
        except Exception:
            continue

        out[resume_min] = {
            "time_min": time_min,
            "resume_min": resume_min,
            "volume_m3": volume,
        }

    return out


# -------------------------------------------------
# Парсинг sobv.parse_flow_d (каналы)
# -------------------------------------------------
# Строка:
# time | resume | ch0_min | ch0_max | ch1_min | ch1_max | ch3 | ch4 | ch5 | ch6 | ch7_min | ch7_max | ch8
# -------------------------------------------------

def parse_flow_d_output(text: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for line in (text or "").splitlines():
        line = line.strip()
        if "|" not in line:
            continue
        if line.startswith("time (min)") or line.startswith("-") or "Найдено" in line or "===" in line or "✓" in line:
            continue

        parts = [p.strip() for p in line.split("|")]
        if len(parts) != 13:
            continue

        (
            time_min,
            resume_min,
            ch0_min,
            ch0_max,
            ch1_min,
            ch1_max,
            ch3,
            ch4,
            ch5,
            ch6,
            ch7_min,
            ch7_max,
            ch8,
        ) = parts

        def f(x: str):
            if not x or x.upper() == "NONE":
                return None
            try:
                return float(x)
            except Exception:
                return None

        out[resume_min] = {
            "time_min": time_min,
            "resume_min": resume_min,
            "ch0_min": f(ch0_min),
            "ch0_max": f(ch0_max),
            "ch1_min": f(ch1_min),
            "ch1_max": f(ch1_max),
            "ch3": f(ch3),
            "ch4": f(ch4),
            "ch5": f(ch5),
            "ch6": f(ch6),
            "ch7_min": f(ch7_min),
            "ch7_max": f(ch7_max),
            "ch8": f(ch8),
        }

    return out


# -------------------------------------------------
# JOIN (пункт 5)
# -------------------------------------------------

def join_by_resume_time(
    volumes: dict[str, dict],
    stats: dict[str, dict],
) -> list[dict]:
    """
    Возвращает строки:
    time(min) | resume(min) | volume | ch0..ch8 (из parse_flow_d)
    """
    keys = sorted(set(volumes.keys()) & set(stats.keys()))
    rows: list[dict] = []
    for k in keys:
        row = {}
        row.update(stats[k])
        row["volume_m3"] = volumes[k]["volume_m3"]
        rows.append(row)
    return rows


# -------------------------------------------------
# Добавляем process_type/start/notes из calc_cycles (пункт 6)
# -------------------------------------------------

def enrich_with_cycles(joined_rows: list[dict], cycles_ops: list[dict]) -> list[dict]:
    """
    Ключ: resume_time(min) == stop_operation(min)
    Если по одному stop есть несколько строк из calc_cycles:
      берём ту, у которой start ближе к stop (максимальный start)
    """
    # индекс stop_operation -> список кандидатов
    idx: dict[str, list[dict]] = {}
    for op in cycles_ops:
        idx.setdefault(op["stop_operation"], []).append(op)

    enriched: list[dict] = []

    for r in joined_rows:
        resume = r["resume_min"]
        cands = idx.get(resume, [])
        if not cands:
            continue

        stop_dt = parse_dt_min(resume)
        # выбираем start ближе к stop => max(start_dt)
        best = None
        best_start = None
        for c in cands:
            try:
                sdt = parse_dt_min(c["start_operation"])
            except Exception:
                continue
            if sdt > stop_dt:
                continue
            if best is None or sdt > best_start:
                best = c
                best_start = sdt

        if not best:
            continue

        enriched.append({
            "process_type": best["process_type"],
            "start_operation": best["start_operation"],
            "stop_operation": best["stop_operation"],  # == resume_min
            "notes": best.get("notes", "") or "",
            "volume_m3": r.get("volume_m3"),
            "ch0_min": r.get("ch0_min"),
            "ch0_max": r.get("ch0_max"),
            "ch1_min": r.get("ch1_min"),
            "ch1_max": r.get("ch1_max"),
            "ch3": r.get("ch3"),
            "ch4": r.get("ch4"),
            "ch5": r.get("ch5"),
            "ch6": r.get("ch6"),
            "ch7_min": r.get("ch7_min"),
            "ch7_max": r.get("ch7_max"),
            "ch8": r.get("ch8"),
        })

    return enriched


# -------------------------------------------------
# Запись в ballast_app.db
# -------------------------------------------------

def write_work_sessions(rows: list[dict]) -> int:
    conn = sqlite3.connect(APP_DB)
    cur = conn.cursor()
    try:
        # перезаписываем
        #cur.execute("DELETE FROM work_sessions;")
        #conn.commit()

        for r in rows:
            cur.execute("""
                INSERT INTO work_sessions (
                    process_type,
                    start_operation,
                    stop_operation,
                    notes,
                    volume_m3,
                    ch0_min, ch0_max,
                    ch1_avg,
                    ch3_avg, ch4_avg, ch5_avg, ch6_avg,
                    ch7_min, ch7_max,
                    ch8_avg
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                r["process_type"],
                r["start_operation"],
                r["stop_operation"],
                r.get("notes", ""),
                r.get("volume_m3"),
                r.get("ch0_min"),
                r.get("ch0_max"),
                # в твоей логике это min/max, но колонка называется ch1_avg
                # кладём сюда max как "производительность", чтобы не терять значение
                r.get("ch1_max"),
                r.get("ch3"),
                r.get("ch4"),
                r.get("ch5"),
                r.get("ch6"),
                r.get("ch7_min"),
                r.get("ch7_max"),
                r.get("ch8"),
            ))

        conn.commit()
        return len(rows)
    finally:
        conn.close()


# -------------------------------------------------
# Главная точка
# -------------------------------------------------

def main() -> None:
    print("=== SYNC RAW → APP (NEW PIPELINE) ===")

    check_raw_structure()
    init_app_db()

    # 2) calc_cycles
    calc_out = run_module_capture("sobv.calc_cycles")
    cycles_ops = parse_calc_cycles_output(calc_out)

    # 3) parse_flow_stats (volume)
    vol_out = run_module_capture("sobv.parse_flow_stats")
    volumes = parse_flow_volume_output(vol_out)

    # 4) parse_flow_d (channels)
    d_out = run_module_capture("sobv.parse_flow_d")
    stats = parse_flow_d_output(d_out)

    # 5) join volume+channels by resume_time
    joined = join_by_resume_time(volumes, stats)

    print("\n=== JOINED RESULT (by resume_time(min)) ===")
    print("time (min)  | resume_time (min) | volume m3 | Ch0min | Ch0max | Ch1min | Ch1max | Ch3 | Ch4 | Ch5 | Ch6 | Ch7min | Ch7max | Ch8")
    print("-" * 140)
    for r in joined:
        print(
            f"{r['time_min']} | {r['resume_min']} | {r.get('volume_m3')} | "
            f"{r.get('ch0_min')} | {r.get('ch0_max')} | {r.get('ch1_min')} | {r.get('ch1_max')} | "
            f"{r.get('ch3')} | {r.get('ch4')} | {r.get('ch5')} | {r.get('ch6')} | "
            f"{r.get('ch7_min')} | {r.get('ch7_max')} | {r.get('ch8')}"
        )

    # 6) добавляем calc_cycles по resume_time(min)
    final_rows = enrich_with_cycles(joined, cycles_ops)

    print("\n=== FINAL RESULT (process_type + start/stop + note) ===")
    print("process_type | start_operation | stop_operation | volume m3 | Ch0min | Ch0max | Ch1min | Ch1max | Ch3 | Ch4 | Ch5 | Ch6 | Ch7min | Ch7max | Ch8 | note")
    print("-" * 180)
    for r in final_rows:
        print(
            f"{r['process_type']} | {r['start_operation']} | {r['stop_operation']} | {r.get('volume_m3')} | "
            f"{r.get('ch0_min')} | {r.get('ch0_max')} | {r.get('ch1_min')} | {r.get('ch1_max')} | "
            f"{r.get('ch3')} | {r.get('ch4')} | {r.get('ch5')} | {r.get('ch6')} | "
            f"{r.get('ch7_min')} | {r.get('ch7_max')} | {r.get('ch8')} | {r.get('notes','')}"
        )

    # 7) запись в БД
    written = write_work_sessions(final_rows)
    print(f"\n work_sessions записаны: {written}")
    print("=== ГОТОВО ===")


if __name__ == "__main__":
    main()
