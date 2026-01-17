import tkinter as tk
from tkinter import ttk, messagebox
import subprocess
import sys
from pathlib import Path
import os

# -----------------------------
# Пути и Python
# -----------------------------
from pathlib import Path


if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
PYTHON = sys.executable


# -----------------------------
# Универсальный запуск модулей
# -----------------------------
def run_module(module_name: str):
    try:
        subprocess.run(
            [PYTHON, "-m", module_name],
            check=True
        )
    except subprocess.CalledProcessError as e:
        messagebox.showerror(
            "Ошибка",
            f"Ошибка при запуске:\n{module_name}\n\n{e}"
        )


# -----------------------------
# Действия кнопок
# -----------------------------
def edit_action():
    run_module("sobv.view_ballast_db")


def deduplicate_action():
    run_module("sobv.deduplicate_work_sessions")


def manual_delete_action():
    run_module("sobv.admin_delete_rows")


# -----------------------------
# GUI
# -----------------------------
def main():
    root = tk.Tk()
    root.title("Администрирование БД балласта")
    root.geometry("420x320")
    root.resizable(False, False)

    frame = ttk.Frame(root, padding=20)
    frame.pack(expand=True, fill="both")

    ttk.Label(
        frame,
        text="Режим администратора",
        font=("Segoe UI", 16, "bold")
    ).pack(pady=10)

    ttk.Label(
        frame,
        text="Выберите необходимое действие",
        font=("Segoe UI", 10)
    ).pack(pady=5)

    ttk.Separator(frame).pack(fill="x", pady=10)

    ttk.Button(
        frame,
        text="✏️ Редактирование записей",
        command=edit_action,
        width=40
    ).pack(pady=6)

    ttk.Button(
        frame,
        text="🧹 Удаление дубликатов",
        command=deduplicate_action,
        width=40
    ).pack(pady=6)

    ttk.Button(
        frame,
        text="❌ Ручное удаление записей",
        command=manual_delete_action,
        width=40
    ).pack(pady=6)

    ttk.Separator(frame).pack(fill="x", pady=12)

    ttk.Button(
        frame,
        text="Закрыть",
        command=root.destroy,
        width=40
    ).pack(pady=6)

    root.mainloop()


# -----------------------------
if __name__ == "__main__":
    main()
