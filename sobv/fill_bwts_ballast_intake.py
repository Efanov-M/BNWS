from __future__ import annotations

import sqlite3
from pathlib import Path
import tkinter as tk
from tkinter import ttk
import sys
import os

# -------------------------------------------------
# НАСТРОЙКИ
# -------------------------------------------------


if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data/02_app_db/ballast_app.db"

TEMPLATE_PATH = BASE_DIR / "data/04_templates/bwts_operation_report.html"
OUTPUT_PATH = BASE_DIR / "reports/bwts_operation_report_filled.html"

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

TOTAL_TANKS = 6  # фиксировано на данном этапе


# -------------------------------------------------
# ЗАГРУЗКА ОПЕРАЦИИ ИЗ БД
# -------------------------------------------------

def load_ballast_operation(date: str, operation_type: str) -> dict:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    row = cur.execute("""
        SELECT
            location,
            process_type,
            start_operation,
            stop_operation,
            volume_m3,
            notes
        FROM work_sessions
        WHERE trim(process_type) LIKE ?
          AND (
                substr(start_operation, 1, 10) = ?
             OR substr(stop_operation, 1, 10) = ?
          )
        ORDER BY start_operation
        LIMIT 1
    """, (f"%{operation_type}%", date, date)).fetchone()

    conn.close()

    if not row:
        raise RuntimeError(
            f"Не найдена операция '{operation_type}' за дату {date}"
        )

    return dict(row)


# -------------------------------------------------
# РУЧНОЙ ВВОД ОБЪЁМОВ ПО ТАНКАМ
# -------------------------------------------------

def tank_volume_dialog(total_volume: float) -> dict:
    """
    Окно ручного ввода объёмов по танкам.
    Сумма должна быть РОВНО total_volume.
    Возвращает dict: {tank_name: volume}
    """

    tanks = [
        "FP",
        "WB1P", "WB1S",
        "WB2P", "WB2S",
        "WB3P", "WB3S",
        "WB4P", "WB4S",
        "WB5P", "WB5S",
        "WB6P", "WB6S",
        "WB7P", "WB7S",
    ]

    result: dict[str, float] = {}
    finished = {"ok": False}

    root = tk.Tk()
    root.title("BALLAST WATER SOURCE")
    root.geometry("460x620")
    root.resizable(False, False)

    ttk.Label(
        root,
        text=f"Введите объёмы по танкам (ровно {total_volume} m³)",
        font=("Segoe UI", 11, "bold")
    ).pack(pady=10)

    canvas = tk.Canvas(root, borderwidth=0, height=440)
    frame = ttk.Frame(canvas)
    scrollbar = ttk.Scrollbar(root, orient="vertical", command=canvas.yview)

    canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    canvas.create_window((0, 0), window=frame, anchor="nw")

    def on_frame_configure(event):
        canvas.configure(scrollregion=canvas.bbox("all"))

    frame.bind("<Configure>", on_frame_configure)

    entries: dict[str, tk.StringVar] = {}

    for tank in tanks:
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=3, padx=12)

        ttk.Label(row, text=tank, width=8).pack(side="left")

        var = tk.StringVar()
        ttk.Entry(row, textvariable=var, width=14).pack(side="right")

        entries[tank] = var

    status = ttk.Label(root, text="", foreground="red")
    status.pack(pady=6)

    finish = ttk.Label(root, text="", foreground="green", font=("Segoe UI", 10, "bold"))
    finish.pack(pady=4)

    def on_save():
        total = 0.0
        temp = {}

        for tank, var in entries.items():
            val = var.get().strip()
            if not val:
                continue
            try:
                v = float(val)
                if v < 0:
                    raise ValueError
            except ValueError:
                status.config(text=f"Ошибка ввода в танке {tank}")
                finish.config(text="")
                return

            temp[tank] = v
            total += v

        if total > total_volume:
            status.config(text=f"❌ Превышение: {total} > {total_volume} m³")
            finish.config(text="")
            return

        if total < total_volume:
            status.config(text=f"❌ Недобор: {total} < {total_volume} m³")
            finish.config(text="")
            return

        # ✅ ФИНИШ
        status.config(text="")
        finish.config(text="✔ ФИНИШ: объём распределён корректно")

        result.clear()
        result.update(temp)

        finished["ok"] = True
        ok_button.config(state="normal")

    btn_frame = ttk.Frame(root)
    btn_frame.pack(pady=14)

    ttk.Button(
        btn_frame,
        text="Проверить / Сохранить",
        command=on_save,
        width=26
    ).pack(side="left", padx=6)

    def on_ok():
        if finished["ok"]:
            root.destroy()

    ok_button = ttk.Button(
        btn_frame,
        text="OK / Далее",
        command=on_ok,
        width=18,
        state="disabled"
    )
    ok_button.pack(side="left", padx=6)

    root.mainloop()

    return result

# -------------------------------------------------
# ЗАПОЛНЕНИЕ HTML-ШАБЛОНА
# -------------------------------------------------

def fill_template(operation_row: dict, tanks: dict):
    html = TEMPLATE_PATH.read_text(encoding="utf-8")

    # TOTAL BALLAST
    html = html.replace(
        "{{TOTAL_BW_ON_BOARD}}",
        str(operation_row["volume_m3"])
    )

    # ТАНКИ
    for tank, volume in tanks.items():
        key = tank.replace("/", "_").replace(" ", "_")

        html = html.replace(
            f"{{{{{key}_SRC_VOL}}}}", str(volume)
        )
        html = html.replace(
            f"{{{{{key}_SRC_DATE}}}}", operation_row["stop_operation"][:10]
        )
        html = html.replace(
            f"{{{{{key}_SRC_PORT}}}}", operation_row["location"]
        )

    # КОЛИЧЕСТВО ТАНКОВ
    no_tanks_in_ballast = len(tanks)
    no_tanks_not_exchanged = TOTAL_TANKS - no_tanks_in_ballast

    html = html.replace(
        "{{NO_TANKS_IN_BALLAST}}",
        str(no_tanks_in_ballast)
    )
    html = html.replace(
        "{{NO_TANKS_NOT_EXCHANGED}}",
        str(no_tanks_not_exchanged)
    )

    OUTPUT_PATH.write_text(html, encoding="utf-8")


# -------------------------------------------------
# ТОЧКА ВХОДА
# -------------------------------------------------

def main():
    if len(sys.argv) != 3:
        raise RuntimeError(
            "Ожидаются аргументы: <operation_type> <YYYY-MM-DD>"
        )

    operation_type = sys.argv[1]
    date = sys.argv[2]

    operation_row = load_ballast_operation(date, operation_type)

    tanks = tank_volume_dialog(operation_row["volume_m3"])

    fill_template(operation_row, tanks)

    print(f"✅ HTML сформирован: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
