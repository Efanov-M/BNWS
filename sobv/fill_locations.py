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
APP_DB = BASE_DIR / "data" / "02_app_db" / "ballast_app.db"


# -------------------------------------------------
# Работа с БД
# -------------------------------------------------

def load_sessions_without_location():
    conn = sqlite3.connect(APP_DB)
    cur = conn.cursor()

    rows = cur.execute("""
        SELECT
            id,
            process_type,
            start_operation,
            stop_operation,
            volume_m3
        FROM work_sessions
        WHERE location IS NULL OR location = ''
        ORDER BY start_operation
    """).fetchall()

    conn.close()
    return rows


def update_location(session_id: int, location: str):
    conn = sqlite3.connect(APP_DB)
    cur = conn.cursor()

    cur.execute("""
        UPDATE work_sessions
        SET location = ?
        WHERE id = ?
    """, (location, session_id))

    conn.commit()
    conn.close()


# -------------------------------------------------
# GUI
# -------------------------------------------------

class LocationApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Заполнение места операции")

        self.sessions = load_sessions_without_location()
        self.index = 0

        self.label_info = tk.Label(root, text="", justify="left", font=("Arial", 11))
        self.label_info.pack(padx=10, pady=10)

        self.entry_location = tk.Entry(root, width=40)
        self.entry_location.pack(padx=10, pady=5)

        self.btn_save = tk.Button(root, text="Сохранить", command=self.save_location)
        self.btn_save.pack(pady=10)

        self.load_next()

    def load_next(self):
        if self.index >= len(self.sessions):
            messagebox.showinfo("Готово", "Все операции уже имеют место проведения.")
            self.root.destroy()
            return

        session = self.sessions[self.index]
        self.current_id = session[0]

        info_text = (
            f"Привет!\n\n"
            f"Введите место проведения операции:\n\n"
            f"{session[1]} | {session[2]} → {session[3]} | {session[4]} м³"
        )

        self.label_info.config(text=info_text)
        self.entry_location.delete(0, tk.END)

    def save_location(self):
        location = self.entry_location.get().strip()

        if not location:
            messagebox.showwarning("Ошибка", "Поле 'Место' не может быть пустым.")
            return

        update_location(self.current_id, location)
        self.index += 1
        self.load_next()


# -------------------------------------------------
# Точка входа
# -------------------------------------------------

def main():
    if not APP_DB.exists():
        messagebox.showerror("Ошибка", f"БД не найдена:\n{APP_DB}")
        return

    root = tk.Tk()
    app = LocationApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
