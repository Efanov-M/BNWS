from pathlib import Path
import sqlite3


# Базовая папка проекта (BNWAS)
BASE_DIR = Path(__file__).resolve().parent.parent

# Папки с данными
DATA_DIR = BASE_DIR / "data"
RAW_ROOT = DATA_DIR / "03_raw_dumps" / "database"
FLOW_DIR = RAW_ROOT / "Flow"
APP_DB_DIR = DATA_DIR / "02_app_db"

# Пути к нашей БД
APP_DB_PATH = APP_DB_DIR / "ballast_app.db"


def _find_flow_db() -> Path:
    """
    Ищет в папке Flow единственный *.db-файл.

    Ожидаем структуру:
      data/03_raw_dumps/database/Flow/Flow_1.db
    """
    if not FLOW_DIR.exists():
        raise FileNotFoundError(
            f"Не найдена папка с выгрузкой Flow: {FLOW_DIR}\n"
            f"Скопируй папку 'database/Flow' с оборудования в 'data/03_raw_dumps/database/'."
        )

    db_files = list(FLOW_DIR.glob("*.db"))
    if not db_files:
        raise FileNotFoundError(
            f"В папке {FLOW_DIR} нет файлов *.db.\n"
            f"Ожидается хотя бы один, например Flow_1.db"
        )

    # Если несколько .db — пытаемся предпочесть Flow_*.db
    preferred = [p for p in db_files if p.name.startswith("Flow_")]
    if preferred:
        return preferred[0]

    # Иначе берём первый попавшийся
    return db_files[0]


def import_flow_data() -> None:
    """
    Импортирует данные из Flow_X.db (выгрузка оборудования)
    в нашу рабочую БД ballast_app.db:

      - таблица Day -> flow_day
      - таблицы с датами (2025-11-04 и т.п.) -> flow_data

    ВАЖНО:
      * НИЧЕГО не очищаем.
      * Добавляем ТОЛЬКО новые записи, у которых time больше,
        чем MAX(time) в наших таблицах flow_day / flow_data.
    """

    flow_db_path = _find_flow_db()

    if not APP_DB_PATH.exists():
        raise FileNotFoundError(
            f"Не найдена рабочая БД ballast_app.db по пути: {APP_DB_PATH}.\n"
            f"Сначала запусти инициализацию: python -m sobv.db_init"
        )

    print(f"Использую файл выгрузки Flow: {flow_db_path}")

    # Открываем исходную БД с данными от оборудования
    src_conn = sqlite3.connect(flow_db_path)
    # Открываем нашу рабочую БД
    dst_conn = sqlite3.connect(APP_DB_PATH)

    try:
        src_cur = src_conn.cursor()
        dst_cur = dst_conn.cursor()

        # --- 1) Определяем, до какого времени у нас уже есть данные ---

        dst_cur.execute("SELECT MAX(time) FROM flow_day;")
        row = dst_cur.fetchone()
        last_day_time = row[0] if row and row[0] is not None else None

        dst_cur.execute("SELECT MAX(time) FROM flow_data;")
        row = dst_cur.fetchone()
        last_flow_time = row[0] if row and row[0] is not None else None

        print(f"Последнее время в flow_day:  {last_day_time}")
        print(f"Последнее время в flow_data: {last_flow_time}")

        # --- 2) Получаем список таблиц в исходной БД ---

        src_cur.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%';
            """
        )
        tables = [row[0] for row in src_cur.fetchall()]
        print(f"Найдено таблиц в {flow_db_path.name}: {tables}")

        # --- 3) Импортируем таблицу Day -> flow_day (только новые записи) ---

        if "Day" in tables:
            print("Импортирую таблицу Day -> flow_day (только новые строки)...")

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
                    "INSERT INTO flow_day (time, n) VALUES (?, ?);",
                    rows,
                )
                print(f"  Добавлено новых строк в flow_day: {len(rows)}")
            else:
                print("  Новых строк в Day нет.")
        else:
            print("ВНИМАНИЕ: в Flow_BD нет таблицы Day")

        # --- 4) Импортируем все таблицы с данными по датам -> flow_data ---

        date_tables = [t for t in tables if t != "Day"]

        total_new_rows = 0

        for table_name in date_tables:
            print(f"Импортирую данные из таблицы {table_name} -> flow_data (только новые)...")

            if last_flow_time is None:
                query = f'SELECT time, ch0, ch1, ch2, ch3, ch4, ch5, ch6, ch7, ch8 FROM "{table_name}" ORDER BY time;'
                src_cur.execute(query)
            else:
                query = f'''
                    SELECT time, ch0, ch1, ch2, ch3, ch4, ch5, ch6, ch7, ch8
                    FROM "{table_name}"
                    WHERE time > ?
                    ORDER BY time;
                '''
                src_cur.execute(query, (last_flow_time,))

            rows = src_cur.fetchall()
            if not rows:
                print(f"  Новых строк из {table_name} нет.")
                continue

            dst_cur.executemany(
                """
                INSERT INTO flow_data (
                    time, ch0, ch1, ch2, ch3, ch4, ch5, ch6, ch7, ch8
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                rows,
            )

            print(f"  Добавлено новых строк из {table_name}: {len(rows)}")
            total_new_rows += len(rows)

        dst_conn.commit()
        print(f"Импорт Flow завершён. Всего новых строк в flow_data: {total_new_rows}")

        print(
            "\nФиксация назначения каналов Flow:\n"
            "  ch0 — Нагрузка (kW)\n"
            "  ch1 — Производительность, м³/ч (расход через систему)\n"
            "  ch2 — Количество обработанной воды (накопленный объём)\n"
            "  ch7 — Доза излучения (mJ/см²)\n"
            "  ch8 — Температура воды (°C)\n"
        )

    finally:
        src_conn.close()
        dst_conn.close()


if __name__ == "__main__":
    import_flow_data()
