# sobv/select_bwts_operation.py
from __future__ import annotations
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path


import sys

import os

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data/02_app_db/ballast_app.db"


def select_ballast_operation() -> tuple[str, str] | None:
    root = tk.Toplevel()
    root.title("Выбор балластной операции")
    root.geometry("500x400")
    root.resizable(False, False)

    result = None

    ttk.Label(root, text="Период С (YYYY-MM)").pack()
    from_var = tk.StringVar()
    ttk.Entry(root, textvariable=from_var).pack()

    ttk.Label(root, text="Период ПО (YYYY-MM)").pack()
    to_var = tk.StringVar()
    ttk.Entry(root, textvariable=to_var).pack()

    listbox = tk.Listbox(root, height=10)
    listbox.pack(fill="both", expand=True, pady=10)

    operations = []

    def search():
        listbox.delete(0, tk.END)
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        rows = cur.execute("""
            SELECT substr(stop_operation,1,10) AS date, location
            FROM work_sessions
            WHERE process_type LIKE '%балласт%'
              AND substr(stop_operation,1,7) BETWEEN ? AND ?
            ORDER BY stop_operation
        """, (from_var.get(), to_var.get())).fetchall()

        conn.close()

        if not rows:
            messagebox.showinfo("Нет данных", "Операции не найдены")
            return

        operations.clear()
        for r in rows:
            operations.append((r["date"], r["location"]))
            listbox.insert(tk.END, f"{r['date']} | {r['location']}")

    def confirm():
        nonlocal result
        sel = listbox.curselection()
        if not sel:
            return
        result = operations[sel[0]]
        root.destroy()

    ttk.Button(root, text="Найти", command=search).pack()
    ttk.Button(root, text="Выбрать", command=confirm).pack()

    root.grab_set()
    root.wait_window()
    return result
