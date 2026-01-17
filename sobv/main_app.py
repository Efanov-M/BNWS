import tkinter as tk
from tkinter import ttk, messagebox
import subprocess
import sys
from pathlib import Path
import threading
import runpy

if getattr(sys, "frozen", False) and len(sys.argv) >= 3 and sys.argv[1] == "-m":
    runpy.run_module(sys.argv[2], run_name="__main__")
    raise SystemExit(0)

import os

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

PYTHON = sys.executable


# -----------------------------
# Утилита запуска модулей
# -----------------------------
def run_module(module_name, status_label=None):
    try:
        if status_label:
            status_label.config(text=f"▶ Запуск {module_name} ...")
            status_label.update_idletasks()

        subprocess.run(
            [PYTHON, "-m", module_name],
            check=True
        )
        return True
    except subprocess.CalledProcessError as e:
        messagebox.showerror(
            "Ошибка",
            f"Ошибка при выполнении {module_name}\n\n{e}"
        )
        return False


# -----------------------------
# СИНХРОНИЗАЦИЯ
# -----------------------------
def sync_action(status_label):
    def task():
        steps = [
            "sobv.import_alarms",
            "sobv.import_cycle",
            "sobv.import_flow",
            "sobv.sync_raw_to_app",
        ]

        for i, step in enumerate(steps, start=1):
            status_label.config(
                text=f"Синхронизация: {i}/{len(steps)} → {step}"
            )
            if not run_module(step, status_label):
                return

        status_label.config(text="✅ Синхронизация выполнена")
        messagebox.showinfo(
            "Готово",
            "Синхронизация выполнена успешно"
        )

    threading.Thread(target=task, daemon=True).start()


# -----------------------------
# МЕСТОПОЛОЖЕНИЕ
# -----------------------------
def location_action():
    if run_module("sobv.fill_locations"):
        messagebox.showinfo(
            "Готово",
            "Местоположение успешно внесено"
        )


# -----------------------------
# ИСТОРИЯ ОПЕРАЦИЙ
# -----------------------------
def history_action():
    run_module("sobv.generate_bwts_report")


# -----------------------------
# РЕЖИМ АДМИНИСТРАТОРА
# -----------------------------
def admin_action():
    try:
        subprocess.run(
            [PYTHON, "-m", "sobv.admin_tools"],
            check=True
        )
    except subprocess.CalledProcessError as e:
        messagebox.showerror(
            "Ошибка",
            f"Не удалось запустить режим администратора\n\n{e}"
        )

# -----------------------------
# РЕЖИМ БАЛЛАСТ РЕПОРТ ИМО
# -----------------------------
def gui_ballast_report_action():
    run_module("sobv.gui_fill_bwts_template")


def print_bwts_report():
    run_module("sobv.print_bwts_report")
# -----------------------------
# GUI
# -----------------------------
def main():
    root = tk.Tk()
    root.title("BWTS Control Panel")
    root.geometry("520x480")
    root.resizable(False, False)

    style = ttk.Style()
    style.theme_use("default")

    frame = ttk.Frame(root, padding=20)
    frame.pack(expand=True, fill="both")

    ttk.Label(
        frame,
        text="BWTS – Панель управления",
        font=("Segoe UI", 16, "bold")
    ).pack(pady=10)

    ttk.Label(
        frame,
        text="Выберите необходимое действие",
        font=("Segoe UI", 10)
    ).pack(pady=5)

    status_label = ttk.Label(frame, text="", foreground="blue")
    status_label.pack(pady=10)

    ttk.Button(
        frame,
        text="🔄 Синхронизация",
        command=lambda: sync_action(status_label),
        width=40
    ).pack(pady=6)

    ttk.Button(
        frame,
        text="📍 Местоположение",
        command=location_action,
        width=40
    ).pack(pady=6)

    ttk.Button(
        frame,
        text="📊 История балластных операций",
        command=history_action,
        width=40
    ).pack(pady=6)

    ttk.Separator(frame).pack(fill="x", pady=12)

    ttk.Button(
        frame,
        text="🔐 Режим администратора",
        command=admin_action,
        width=40
    ).pack(pady=6)

    ttk.Separator(frame).pack(fill="x", pady=12)

    ttk.Button(
        frame,
        text="📄 BALLAST REPORT",
        command=gui_ballast_report_action,
        width=40
    ).pack(pady=6)

    ttk.Button(
        frame,
        text="🚢 Печать предыдущих BALLAST REPORT",
        command=print_bwts_report,
        width=40
    ).pack(pady=6)

    root.mainloop()


if __name__ == "__main__":
    main()
