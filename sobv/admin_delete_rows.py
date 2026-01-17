from __future__ import annotations

import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path
import os

import sys

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
# -----------------------------
# НАСТРОЙКИ
# -----------------------------
PASSWORD = "EfanovM"


DB_PATH = BASE_DIR / "data/02_app_db/ballast_app.db"

# -----------------------------
# ЗАГРУЗКА ДАННЫХ
# -----------------------------
def load_rows():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    rows = cur.execute("""
        SELECT
            id,
            process_type,
            start_operation,
            stop_operation,
            volume_m3,
            notes
        FROM work_sessions
        ORDER BY start_operation
    """).fetchall()
    conn.close()
    return rows


def delete_row(row_id: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM work_sessions WHERE id = ?", (row_id,))
    conn.commit()
    conn.close()

# -----------------------------
# GUI
# -----------------------------
def run_gui():
    # ---- пароль ----
    pwd = simpledialog.askstring(
        "Режим администратора",
        "Введите пароль администратора:",
        show="*"
    )

    if pwd is None:
        return  # пользователь нажал "Отмена"

    if pwd != PASSWORD:
        messagebox.showerror("Доступ запрещён", "Неверный пароль администратора")
        return

    # ---- окно ----
    root = tk.Tk()
    root.title("Администратор — удаление записей")
    root.geometry("950x520")

    cols = ("id", "process", "start", "stop", "volume", "notes")
    tree = ttk.Treeview(root, columns=cols, show="headings")

    tree.heading("id", text="ID")
    tree.heading("process", text="Режим")
    tree.heading("start", text="Начало")
    tree.heading("stop", text="Окончание")
    tree.heading("volume", text="Балласт (м³)")
    tree.heading("notes", text="Примечания")

    tree.column("id", width=60, anchor="center")
    tree.column("process", width=140)
    tree.column("start", width=150)
    tree.column("stop", width=150)
    tree.column("volume", width=100, anchor="center")
    tree.column("notes", width=350)

    tree.pack(fill="both", expand=True, padx=10, pady=10)

    # ---- загрузка ----
    def refresh():
        tree.delete(*tree.get_children())
        for r in load_rows():
            tree.insert("", "end", values=r)

    refresh()

    # ---- удаление ----
    def delete_selected():
        sel = tree.selection()
        if not sel:
            messagebox.showwarning("Нет выбора", "Выберите строку для удаления")
            return

        values = tree.item(sel[0], "values")
        row_id = values[0]

        confirm = messagebox.askyesno(
            "Подтверждение удаления",
            "Вы уверены, что хотите удалить выбранную запись?\n\n"
            "Операция необратима."
        )

        if not confirm:
            return  # откат

        delete_row(row_id)
        refresh()
        messagebox.showinfo("Готово", "Запись успешно удалена")

    ttk.Button(
        root,
        text="❌ Удалить выбранную запись",
        command=delete_selected
    ).pack(pady=10)

    root.mainloop()

# -----------------------------
if __name__ == "__main__":
    run_gui()
