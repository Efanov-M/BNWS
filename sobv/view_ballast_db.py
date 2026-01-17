from __future__ import annotations

import sqlite3
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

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
TABLE = "work_sessions"

# Разрешённые для редактирования поля
EDITABLE_COLUMNS = {"location", "volume_m3", "notes"}


# -------------------------------------------------
# DB helpers
# -------------------------------------------------

def ensure_db():
    if not DB_PATH.exists():
        raise RuntimeError(f"БД не найдена: {DB_PATH}")


def load_data():
    ensure_db()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    try:
        cur.execute(f"PRAGMA table_info({TABLE});")
        columns = [c[1] for c in cur.fetchall()]

        cur.execute(f"SELECT * FROM {TABLE} ORDER BY start_operation;")
        rows = cur.fetchall()

        return columns, rows
    finally:
        conn.close()


def update_cell(row_id: int, column: str, value: str):
    ensure_db()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    try:
        cur.execute(
            f"UPDATE {TABLE} SET {column} = ? WHERE id = ?",
            (value, row_id)
        )
        conn.commit()
    finally:
        conn.close()


# -------------------------------------------------
# GUI
# -------------------------------------------------

class BallastApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Ballast DB — work_sessions")
        self.geometry("1600x650")

        self.columns: list[str] = []
        self.tree: ttk.Treeview | None = None

        self.editor: tk.Entry | None = None
        self.edit_item = None
        self.edit_column = None

        self._build_ui()
        self._load_table()

    def _build_ui(self):
        label = tk.Label(
            self,
            text="Двойной клик по location / volume_m3 / notes для редактирования",
            font=("Arial", 13, "bold"),
        )
        label.pack(pady=6)

        frame = ttk.Frame(self)
        frame.pack(fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(frame, show="headings")
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.bind("<Double-1>", self._start_edit)

    def _load_table(self):
        columns, rows = load_data()
        self.columns = columns

        self.tree["columns"] = columns

        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=120, anchor=tk.CENTER)

        for row in rows:
            self.tree.insert("", tk.END, values=row)

    # -------------------------------------------------

    def _start_edit(self, event):
        if self.editor:
            return

        region = self.tree.identify("region", event.x, event.y)
        if region != "cell":
            return

        row_id = self.tree.identify_row(event.y)
        col_id = self.tree.identify_column(event.x)

        col_index = int(col_id[1:]) - 1
        column = self.columns[col_index]

        if column not in EDITABLE_COLUMNS:
            messagebox.showinfo(
                "Редактирование запрещено",
                f"Поле '{column}' нельзя редактировать"
            )
            return

        x, y, w, h = self.tree.bbox(row_id, col_id)
        value = self.tree.item(row_id, "values")[col_index]

        self.edit_item = row_id
        self.edit_column = column

        self.editor = tk.Entry(self.tree)
        self.editor.place(x=x, y=y, width=w, height=h)
        self.editor.insert(0, value if value is not None else "")
        self.editor.focus()

        self.editor.bind("<Return>", self._save_edit)
        self.editor.bind("<Escape>", self._cancel_edit)

    def _save_edit(self, event):
        new_value = self.editor.get()

        values = list(self.tree.item(self.edit_item, "values"))
        row_pk = int(values[0])  # id — первый столбец

        # Проверка volume
        if self.edit_column == "volume_m3":
            try:
                float(new_value)
            except ValueError:
                messagebox.showerror(
                    "Ошибка",
                    "volume_m3 должен быть числом"
                )
                return

        update_cell(row_pk, self.edit_column, new_value)

        col_index = self.columns.index(self.edit_column)
        values[col_index] = new_value
        self.tree.item(self.edit_item, values=values)

        self._end_edit()

    def _cancel_edit(self, event):
        self._end_edit()

    def _end_edit(self):
        if self.editor:
            self.editor.destroy()
        self.editor = None
        self.edit_item = None
        self.edit_column = None


# -------------------------------------------------
# Entry point
# -------------------------------------------------

if __name__ == "__main__":
    app = BallastApp()
    app.mainloop()
