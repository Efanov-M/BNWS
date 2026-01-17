from __future__ import annotations

import sqlite3
from pathlib import Path
import tkinter as tk
from tkinter import messagebox


# -------------------------------------------------
# Пути
# -------------------------------------------------

import sys
import os
if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data/02_app_db/ballast_app.db"


# -------------------------------------------------
# Поиск дубликатов (общая логика)
# -------------------------------------------------
def find_duplicate_ids(conn: sqlite3.Connection) -> list[int]:
    cur = conn.cursor()

    rows = cur.execute("""
        SELECT id
        FROM work_sessions
        WHERE id NOT IN (
            SELECT MIN(id)
            FROM work_sessions
            GROUP BY
                process_type,
                start_operation,
                stop_operation,
                notes,
                volume_m3,
                ch0_min,
                ch0_max,
                ch1_avg,
                ch3_avg,
                ch4_avg,
                ch5_avg,
                ch6_avg,
                ch7_min,
                ch7_max,
                ch8_avg
        )
    """).fetchall()

    return [r[0] for r in rows]


# -------------------------------------------------
# DRY-RUN
# -------------------------------------------------
def dry_run() -> int:
    conn = sqlite3.connect(DB_PATH)
    try:
        ids = find_duplicate_ids(conn)
        return len(ids)
    finally:
        conn.close()


# -------------------------------------------------
# Реальное удаление
# -------------------------------------------------
def delete_duplicates() -> tuple[int, int]:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    try:
        before = cur.execute(
            "SELECT COUNT(*) FROM work_sessions"
        ).fetchone()[0]

        ids = find_duplicate_ids(conn)

        deleted = 0
        if ids:
            cur.executemany(
                "DELETE FROM work_sessions WHERE id = ?",
                [(i,) for i in ids]
            )
            deleted = cur.rowcount
            conn.commit()

        after = cur.execute(
            "SELECT COUNT(*) FROM work_sessions"
        ).fetchone()[0]

        # Контроль
        if before - after != deleted:
            raise RuntimeError(
                "Ошибка контроля: количество удалённых строк не совпадает"
            )

        return len(ids), deleted

    finally:
        conn.close()


# -------------------------------------------------
# GUI
# -------------------------------------------------
def main():
    if not DB_PATH.exists():
        messagebox.showerror(
            "Ошибка",
            f"База данных не найдена:\n{DB_PATH}"
        )
        return

    root = tk.Tk()
    root.withdraw()

    try:
        # ---------- DRY-RUN ----------
        duplicates_found = dry_run()

        if duplicates_found == 0:
            messagebox.showinfo(
                "Проверка (dry-run)",
                "Дубликаты не найдены.\nБаза данных уже чистая."
            )
            return

        proceed = messagebox.askyesno(
            "Найдены дубликаты (dry-run)",
            f"Найдено дубликатов: {duplicates_found}\n\n"
            "Будут удалены ВСЕ лишние строки,\n"
            "оставив по одной уникальной записи.\n\n"
            "Продолжить удаление?"
        )

        if not proceed:
            messagebox.showinfo(
                "Отменено",
                "Удаление дубликатов отменено.\nДанные не изменены."
            )
            return

        # ---------- DELETE ----------
        found, deleted = delete_duplicates()

        messagebox.showinfo(
            "Успешно",
            "Операция завершена успешно.\n\n"
            f"Найдено дубликатов: {found}\n"
            f"Удалено записей: {deleted}"
        )

    except Exception as e:
        messagebox.showerror(
            "Ошибка",
            f"Ошибка при удалении дубликатов:\n\n{e}"
        )


if __name__ == "__main__":
    main()
