from pathlib import Path
import sqlite3


# Базовая папка проекта (BNWAS)
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
RAW_ROOT = DATA_DIR / "03_raw_dumps" / "database"
CYCLE_DIR = RAW_ROOT / "Cycle"
APP_DB_DIR = DATA_DIR / "02_app_db"
APP_DB_PATH = APP_DB_DIR / "ballast_app.db"


def _find_cycle_db() -> Path:
    """
    Ищет в папке Cycle *.db-файл.

    Ожидаем структуру:
      data/03_raw_dumps/database/Cycle/Cycle_2.db
    """
    if not CYCLE_DIR.exists():
        raise FileNotFoundError(
            f"Не найдена папка с выгрузкой Cycle: {CYCLE_DIR}\n"
            f"Скопируй папку 'database/Cycle' с оборудования в 'data/03_raw_dumps/database/'."
        )

    db_files = list(CYCLE_DIR.glob("*.db"))
    if not db_files:
        raise FileNotFoundError(
            f"В папке {CYCLE_DIR} нет файлов *.db.\n"
            f"Ожидается хотя бы один, например Cycle_2.db"
        )

    preferred = [p for p in db_files if p.name.startswith("Cycle_")]
    if preferred:
        return preferred[0]

    return db_files[0]


def import_cycle_data() -> None:
    """
    Импортирует данные из Cycle_X.db в нашу рабочую БД ballast_app.db.

    Сейчас важно главное:
      - если база Cycle повреждена (malformed schema / invalid rootpage),
        мы НЕ падаем, а просто пропускаем импорт Cycle с предупреждением.
    """

    cycle_db_path = _find_cycle_db()

    if not APP_DB_PATH.exists():
        raise FileNotFoundError(
            f"Не найдена рабочая БД ballast_app.db по пути: {APP_DB_PATH}.\n"
            f"Сначала запусти инициализацию: python -m sobv.db_init"
        )

    print(f"Использую файл выгрузки Cycle: {cycle_db_path}")

    src_conn = sqlite3.connect(cycle_db_path)
    dst_conn = sqlite3.connect(APP_DB_PATH)

    try:
        src_cur = src_conn.cursor()
        dst_cur = dst_conn.cursor()

        try:
            # --- 1) Максимальное время, которое уже есть в наших таблицах ---

            dst_cur.execute("SELECT MAX(time) FROM cycle_day;")
            row = dst_cur.fetchone()
            last_day_time = row[0] if row and row[0] is not None else None

            dst_cur.execute("SELECT MAX(time) FROM cycle_data;")
            row = dst_cur.fetchone()
            last_cycle_time = row[0] if row and row[0] is not None else None

            print(f"Последнее время в cycle_day:  {last_day_time}")
            print(f"Последнее время в cycle_data: {last_cycle_time}")

            # --- 2) Список таблиц в исходной БД ---

            src_cur.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                  AND name NOT LIKE 'sqlite_%';
                """
            )
            tables = [row[0] for row in src_cur.fetchall()]
            print(f"Найдено таблиц в {cycle_db_path.name}: {tables}")

            # --- 3) Импорт Day -> cycle_day (только новые строки) ---

            if "Day" in tables:
                print("Импортирую таблицу Day -> cycle_day (только новые строки)...")

                if last_day_time is None:
                    src_cur.execute("SELECT time, n FROM Day ORDER BY time;")
                else:
                    src_cur.execute(
                        "SELECT time, n FROM Day WHERE time > ? ORDER BY time;",
                        (last_day_time,),
                    )

                rows = src_cur.fetchall()

                if rows:
                    dst_cur.executemany(
                        "INSERT INTO cycle_day (time, n) VALUES (?, ?);",
                        rows,
                    )
                    print(f"  Добавлено новых строк в cycle_day: {len(rows)}")
                else:
                    print("  Новых строк в Day нет.")
            else:
                print("ВНИМАНИЕ: в Cycle_БД нет таблицы Day")

            # --- 4) Импорт таблиц-дат -> cycle_data (ch0..ch3) ---

            date_tables = [t for t in tables if t != "Day"]

            total_new_rows = 0

            for table_name in date_tables:
                print(f"Импортирую данные из таблицы {table_name} -> cycle_data (только новые)...")

                if last_cycle_time is None:
                    query = f'''
                        SELECT time, ch0, ch1, ch2, ch3
                        FROM "{table_name}"
                        ORDER BY time;
                    '''
                    src_cur.execute(query)
                else:
                    query = f'''
                        SELECT time, ch0, ch1, ch2, ch3
                        FROM "{table_name}"
                        WHERE time > ?
                        ORDER BY time;
                    '''
                    src_cur.execute(query, (last_cycle_time,))

                rows = src_cur.fetchall()

                if not rows:
                    print(f"  Новых строк из {table_name} нет.")
                    continue

                dst_cur.executemany(
                    """
                    INSERT INTO cycle_data (
                        time, ch0, ch1, ch2, ch3
                    ) VALUES (?, ?, ?, ?, ?);
                    """,
                    rows,
                )
                print(f"  Добавлено новых строк из {table_name}: {len(rows)}")
                total_new_rows += len(rows)

            dst_conn.commit()
            print(f"Импорт Cycle завершён. Всего новых строк в cycle_data: {total_new_rows}")

        except sqlite3.DatabaseError as e:
            # Ловим любые "malformed schema (2025-11-17) - invalid rootpage" и подобные
            print(
                "\n=== ВНИМАНИЕ: проблема с базой Cycle ===\n"
                f"{e}\n"
                "База Cycle повреждена, импорт Cycle_2.db пропущен.\n"
                "Это НЕ критично для логики расчётов по Flow/ALARMs.\n"
            )

    finally:
        src_conn.close()
        dst_conn.close()


if __name__ == "__main__":
    import_cycle_data()
