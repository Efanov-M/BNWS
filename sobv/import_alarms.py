from pathlib import Path
import sqlite3


# Базовая папка проекта (BNWAS)
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
RAW_ROOT = DATA_DIR / "03_raw_dumps" / "database"
ALARM_DIR = RAW_ROOT / "ALARM"
APP_DB_DIR = DATA_DIR / "02_app_db"
APP_DB_PATH = APP_DB_DIR / "ballast_app.db"


def _find_alarm_db() -> Path:
    """
    Ищет в папке ALARM единственный *.db-файл.

    Ожидаем:
      data/03_raw_dumps/database/ALARM/ALARM_64.db
    """
    if not ALARM_DIR.exists():
        raise FileNotFoundError(
            f"Не найдена папка с выгрузкой ALARM: {ALARM_DIR}\n"
            f"Скопируй папку 'database/ALARM' с оборудования в 'data/03_raw_dumps/database/'."
        )

    db_files = list(ALARM_DIR.glob("*.db"))
    if not db_files:
        raise FileNotFoundError(
            f"В папке {ALARM_DIR} нет файлов *.db.\n"
            f"Ожидается хотя бы один, например ALARM_64.db"
        )

    preferred = [p for p in db_files if p.name.startswith("ALARM_")]
    if preferred:
        return preferred[0]

    return db_files[0]


def import_alarms() -> None:
    """
    Импортирует события из ALARM_X.db в таблицу alarms нашей БД.

    ВАЖНО:
      * НЕ очищаем таблицу alarms.
      * Добавляем только новые события: time > MAX(time) в нашей таблице.
    """

    alarm_db_path = _find_alarm_db()

    if not APP_DB_PATH.exists():
        raise FileNotFoundError(
            f"Не найдена рабочая БД ballast_app.db по пути: {APP_DB_PATH}.\n"
            f"Сначала запусти инициализацию: python -m sobv.db_init"
        )

    print(f"Использую файл выгрузки ALARM: {alarm_db_path}")

    src_conn = sqlite3.connect(alarm_db_path)
    dst_conn = sqlite3.connect(APP_DB_PATH)

    try:
        src_cur = src_conn.cursor()
        dst_cur = dst_conn.cursor()

        # --- 1) Берём максимальное время уже импортированных событий ---

        dst_cur.execute("SELECT COUNT(*) FROM alarms;")
        total_before = dst_cur.fetchone()[0]

        dst_cur.execute("SELECT MAX(time) FROM alarms;")
        row = dst_cur.fetchone()
        last_alarm_time = row[0] if row and row[0] is not None else None

        print(f"Всего записей в alarms до импорта: {total_before}")
        print(f"Последнее время в alarms: {last_alarm_time}")

        # --- 2) Импортируем только новые события из EventTable ---

        # Проверим, что таблица EventTable есть
        src_cur.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type='table'
              AND name='EventTable';
            """
        )
        row = src_cur.fetchone()
        if not row:
            raise RuntimeError(
                f"В {alarm_db_path} не найдена таблица EventTable."
            )

        if last_alarm_time is None:
            # Первый импорт — забираем всё
            src_cur.execute(
                """
                SELECT
                    Time,          -- 0
                    ID,            -- 1
                    GroupNum,      -- 2
                    Level,         -- 3
                    ConfirmState,  -- 4
                    ResumeState,   -- 5
                    ConfirmTime,   -- 6
                    ResumeTime,    -- 7
                    CurrentState,  -- 8
                    Watch          -- 9
                FROM EventTable
                ORDER BY Time;
                """
            )
        else:
            # Есть уже данные — берём только более новые
            src_cur.execute(
                """
                SELECT
                    Time,
                    ID,
                    GroupNum,
                    Level,
                    ConfirmState,
                    ResumeState,
                    ConfirmTime,
                    ResumeTime,
                    CurrentState,
                    Watch
                FROM EventTable
                WHERE Time > ?
                ORDER BY Time;
                """,
                (last_alarm_time,),
            )

        rows = src_cur.fetchall()
        if not rows:
            print("Новых событий в EventTable нет.")
            return

        # Вставляем "как есть" в нашу таблицу alarms
        dst_cur.executemany(
            """
            INSERT INTO alarms (
                time,
                id,
                groupnum,
                level,
                ConfirmState,
                ResumeState,
                ConfirmTime,
                ResumeTime,
                CurrentState,
                watch
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            rows,
        )

        dst_conn.commit()

        dst_cur.execute("SELECT COUNT(*) FROM alarms;")
        total_after = dst_cur.fetchone()[0]
        added = total_after - total_before

        print(f"Импорт ALARM завершён. Добавлено новых записей: {added}")

        # Для справки: сколько активных ошибок (как раньше выводили)
        dst_cur.execute(
            "SELECT COUNT(*) FROM alarms WHERE ResumeState > 0;"
        )
        active_count = dst_cur.fetchone()[0]
        print(f"Из них с ResumeState > 0 (активные события / ошибки): {active_count}")

    finally:
        src_conn.close()
        dst_conn.close()


if __name__ == "__main__":
    import_alarms()
