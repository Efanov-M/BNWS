from __future__ import annotations
from datetime import datetime

import tkinter as tk
from tkinter import ttk
from pathlib import Path
import webbrowser
from sobv.select_bwts_operation import select_ballast_operation
from pathlib import Path
import sys
import os

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = BASE_DIR / "data/04_templates/bwts_operation_report.html"
OUTPUT_PATH = BASE_DIR / "data/05_reports/bwts_operation_report_filled.html"

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

# -------------------------------------------------
# ЖЁСТКО ЗАФИКСИРОВАННЫЕ ДАННЫЕ СУДНА
# -------------------------------------------------
FIXED_SHIP_DATA = {
    "SHIP_NAME": "Assia / Ассия",
    "OWNER": "Prime Shipping LLC / Прайм Шиппинг",
    "FLAG": "Russia / Россия",
    "GROSS_TONNAGE": "5167",
    "TYPE": "Oil / Chemical tanker / Танкер / Химовоз",
    "IMO": "9624304",
    "CALL_SIGN": "UBKI5",
    "TOTAL_BW_ON_BOARD": "4061.36",
}

# -------------------------------------------------
# ЗАГЛУШКИ (ПОТОМ ЗАМЕНИМ ЛОГИКОЙ)
# -------------------------------------------------
AUTO_SRC_DATE = "2025-11-16"
AUTO_SRC_PORT = "NOVOROSSIYSK"

AUTO_MGMT_DATE = "2025-11-17"
AUTO_MGMT_START = "42°30'N / 037°40'E"

AUTO_DIS_DATE = "2025-11-18"
AUTO_DIS_PORT = "TUAPSE"

# -------------------------------------------------
# ФУНКЦИИ-МОСТЫ (КНОПКА → ЗАГЛУШКИ)
# -------------------------------------------------

def set_src_context(date: str, port: str):
    global AUTO_SRC_DATE, AUTO_SRC_PORT
    AUTO_SRC_DATE = date
    AUTO_SRC_PORT = port


def set_mgmt_context(date: str, start: str):
    global AUTO_MGMT_DATE, AUTO_MGMT_START
    AUTO_MGMT_DATE = date
    AUTO_MGMT_START = start


def set_dis_context(date: str, port: str):
    global AUTO_DIS_DATE, AUTO_DIS_PORT
    AUTO_DIS_DATE = date
    AUTO_DIS_PORT = port



def run_gui():
    html = TEMPLATE_PATH.read_text(encoding="utf-8")

    root = tk.Tk()
    root.title("BWTS OPERATION REPORT")
    root.geometry("1400x800")

    canvas = tk.Canvas(root)
    scrollbar = ttk.Scrollbar(root, orient="vertical", command=canvas.yview)
    content = ttk.Frame(canvas)

    content.bind(
        "<Configure>",
        lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
    )

    canvas.create_window((0, 0), window=content, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    entries: dict[str, tk.StringVar] = {}
    entries["IMO_GUIDELINES"] = tk.StringVar(value="Yes / Да")
    entries["RESP_OFFICER"] = tk.StringVar()

    # ================= SHIP INFORMATION =================
    ship = ttk.LabelFrame(content, text="1. SHIP INFORMATION")
    ship.grid(row=0, column=0, padx=10, pady=10, sticky="ew")

    ship.grid_columnconfigure(1, weight=1)
    ship.grid_columnconfigure(3, weight=1)

    fields = [
        ("Ship Name", "SHIP_NAME"),
        ("Type", "TYPE"),
        ("Owner", "OWNER"),
        ("IMO", "IMO"),
        ("Flag", "FLAG"),
        ("Call Sign", "CALL_SIGN"),
        ("Gross Tonnage", "GROSS_TONNAGE"),
        ("Arrival Date", "ARRIVAL_DATE"),
        ("Last Port", "LAST_PORT"),
        ("Arrival Port", "ARRIVAL_PORT"),
        ("Next Port", "NEXT_PORT"),
        ("Agent", "AGENT"),
        ("Total BW on Board", "TOTAL_BW_ON_BOARD"),
        ("Total Capacity", "TOTAL_CAPACITY"),
    ]

    for i, (label, key) in enumerate(fields):
        r = i // 2
        c = (i % 2) * 2

        ttk.Label(ship, text=label).grid(
            row=r, column=c, sticky="w", padx=4, pady=3
        )

        var = tk.StringVar()
        entry = ttk.Entry(ship, textvariable=var, width=35)
        entry.grid(row=r, column=c + 1, padx=4, pady=3)

        if key in FIXED_SHIP_DATA:
            var.set(FIXED_SHIP_DATA[key])
            entry.state(["readonly"])

        entries[key] = var

     # ================= КНОПКИ АВТОЗАПОЛНЕНИЯ =================
    btns = ttk.LabelFrame(content, text="Автозаполнение по БД")
    btns.grid(row=2, column=0, padx=10, pady=10, sticky="w")


    def fill_src():
        selected = select_ballast_operation()
        if selected:
            date, port = selected
            set_src_context(date, port)


    def fill_mgmt():
        selected = select_ballast_operation()
        if selected:
           date, start = selected
           set_mgmt_context(date, start)


    def fill_dis():
        selected = select_ballast_operation()
        if selected:
            date, port = selected
            set_dis_context(date, port)


    ttk.Button(
        btns,
        text="Заполнить приём",
        command=fill_src,
        width=25
    ).grid(row=0, column=0, padx=5, pady=5)

    ttk.Button(
        btns,
        text="Заполнить смену",
        command=fill_mgmt,
        width=25
    ).grid(row=0, column=1, padx=5, pady=5)

    ttk.Button(
        btns,
        text="Заполнить откачку",
        command=fill_dis,
         width=25
    ).grid(row=0, column=2, padx=5, pady=5)


    #=============================================================
    def open_footer_dialog():
        win = tk.Toplevel(root)
        win.title("IMO Guidelines & Responsible Officer")
        win.geometry("520x260")
        win.resizable(False, False)
        win.grab_set()

        # --- IMO GUIDELINES ---
        frame_imo = ttk.LabelFrame(
        win,
        text="5. IMO Ballast Water Guidelines (A.868(20))"
        )
        frame_imo.pack(fill="x", padx=10, pady=10)

        imo_var = tk.StringVar(value=entries["IMO_GUIDELINES"].get())

        ttk.Radiobutton(
            frame_imo,
            text="Yes / Да",
            variable=imo_var,
            value="Yes / Да"
        ).pack(anchor="w", padx=10)

        ttk.Radiobutton(
            frame_imo,
            text="No / Нет",
            variable=imo_var,
            value="No / Нет"
        ).pack(anchor="w", padx=10)

        # --- RESPONSIBLE OFFICER ---
        frame_off = ttk.LabelFrame(
            win,
            text="6. Responsible Officer (Printed name, title, signature)"
        )
        frame_off.pack(fill="x", padx=10, pady=10)

        officer_var = tk.StringVar(value=entries["RESP_OFFICER"].get())

        ttk.Label(
            frame_off,
            text="Name and title:"
        ).pack(anchor="w", padx=10)

        ttk.Entry(
            frame_off,
            textvariable=officer_var,
            width=60
        ).pack(padx=10, pady=5)

         # --- BUTTONS ---
        btns = ttk.Frame(win)
        btns.pack(pady=10)

        def save_and_close():
            entries["IMO_GUIDELINES"].set(imo_var.get())
            entries["RESP_OFFICER"].set(officer_var.get())
            win.destroy()

        ttk.Button(
            btns,
            text="OK / Save",
            command=save_and_close,
            width=20
        ).pack(side="left", padx=5)

        ttk.Button(
            btns,
            text="Cancel",
            command=win.destroy,
            width=20
        ).pack(side="left", padx=5)






        # ================= BALLAST WATER TANKS =================
    tanks_info = ttk.LabelFrame(content, text="3. BALLAST WATER TANKS")
    tanks_info.grid(row=1, column=0, padx=10, pady=10, sticky="ew")

    TOTAL_TANKS = 15  # фиксировано по шаблону

    info_fields = [
        ("Total number of ballast tanks", "TOTAL_TANKS", str(TOTAL_TANKS)),
        ("No. of tanks in ballast", "NO_TANKS_IN_BALLAST", ""),
        ("No. of tanks exchanged", "NO_TANKS_EXCHANGED", ""),
        ("No. of tanks not exchanged", "NO_TANKS_NOT_EXCHANGED", ""),
        ("Were treated using BWMS", "BWMS_TREATED", "Yes"),
        ("Manufacturer & model BWMS", "BWMS", "BWTS"),
    ]

    for r, (label, key, default) in enumerate(info_fields):
        ttk.Label(
            tanks_info,
            text=label
        ).grid(row=r, column=0, sticky="w", padx=5, pady=3)

        var = tk.StringVar(value=default)
        entry = ttk.Entry(
            tanks_info,
            textvariable=var,
            width=30
        )
        entry.grid(row=r, column=1, padx=5, pady=3)

        # Жёстко фиксируем то, что не должно редактироваться
        if key in {"TOTAL_TANKS", "BWMS_TREATED"}:
            entry.state(["readonly"])

        entries[key] = var






    # ================= BALLAST WATER HISTORY =================
    history = ttk.LabelFrame(content, text="4. BALLAST WATER HISTORY")
    history.grid(row=3, column=0, padx=10, pady=10, sticky="ew")

    headers = [
        "Tank", "SRC Date", "SRC Port", "SRC Vol",
        "MGMT Date", "MGMT Start", "MGMT End", "MGMT Vol", "Exch %",
        "DIS Date", "DIS Port", "DIS Vol", "Sal ‰"
    ]

    for col, h in enumerate(headers):
        ttk.Label(history, text=h, font=("Segoe UI", 9, "bold")).grid(row=0, column=col, padx=3)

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

    for r, tank in enumerate(tanks, start=1):
        ttk.Label(history, text=tank).grid(row=r, column=0)

        # ---------- SRC ----------
        src_date = tk.StringVar()
        src_port = tk.StringVar()
        src_vol = tk.StringVar()

        entries[f"{tank}_SRC_DATE"] = src_date
        entries[f"{tank}_SRC_PORT"] = src_port
        entries[f"{tank}_SRC_VOL"] = src_vol

        ttk.Entry(history, textvariable=src_date, width=10, state="readonly").grid(row=r, column=1)
        ttk.Entry(history, textvariable=src_port, width=12, state="readonly").grid(row=r, column=2)
        ttk.Entry(history, textvariable=src_vol, width=10).grid(row=r, column=3)

        def on_src_volume_change(*_, t=tank):
            if entries[f"{t}_SRC_VOL"].get().strip():
                entries[f"{t}_SRC_DATE"].set(AUTO_SRC_DATE)
                entries[f"{t}_SRC_PORT"].set(AUTO_SRC_PORT)
            else:
                entries[f"{t}_SRC_DATE"].set("")
                entries[f"{t}_SRC_PORT"].set("")

        src_vol.trace_add("write", on_src_volume_change)

        # ---------- MGMT ----------
        mgmt_date = tk.StringVar()
        mgmt_start = tk.StringVar()
        mgmt_end = tk.StringVar()
        mgmt_vol = tk.StringVar()
        mgmt_exch = tk.StringVar()

        entries[f"{tank}_MGMT_DATE"] = mgmt_date
        entries[f"{tank}_MGMT_START"] = mgmt_start
        entries[f"{tank}_MGMT_END"] = mgmt_end
        entries[f"{tank}_MGMT_VOL"] = mgmt_vol
        entries[f"{tank}_MGMT_EXCH"] = mgmt_exch

        ttk.Entry(history, textvariable=mgmt_date, width=10, state="readonly").grid(row=r, column=4)
        ttk.Entry(history, textvariable=mgmt_start, width=12, state="readonly").grid(row=r, column=5)
        ttk.Entry(history, textvariable=mgmt_end, width=12).grid(row=r, column=6)
        ttk.Entry(history, textvariable=mgmt_vol, width=10).grid(row=r, column=7)
        ttk.Entry(history, textvariable=mgmt_exch, width=8).grid(row=r, column=8)

        def on_mgmt_volume_change(*_, t=tank):
            if entries[f"{t}_MGMT_VOL"].get().strip():
                entries[f"{t}_MGMT_DATE"].set(AUTO_MGMT_DATE)
                entries[f"{t}_MGMT_START"].set(AUTO_MGMT_START)
            else:
                entries[f"{t}_MGMT_DATE"].set("")
                entries[f"{t}_MGMT_START"].set("")

        mgmt_vol.trace_add("write", on_mgmt_volume_change)

        # ---------- DIS ----------
        dis_date = tk.StringVar()
        dis_port = tk.StringVar()
        dis_vol = tk.StringVar()
        dis_sal = tk.StringVar()

        entries[f"{tank}_DIS_DATE"] = dis_date
        entries[f"{tank}_DIS_PORT"] = dis_port
        entries[f"{tank}_DIS_VOL"] = dis_vol
        entries[f"{tank}_DIS_SAL"] = dis_sal

        ttk.Entry(history, textvariable=dis_date, width=10, state="readonly").grid(row=r, column=9)
        ttk.Entry(history, textvariable=dis_port, width=12, state="readonly").grid(row=r, column=10)
        ttk.Entry(history, textvariable=dis_vol, width=10).grid(row=r, column=11)
        ttk.Entry(history, textvariable=dis_sal, width=8).grid(row=r, column=12)

        def on_dis_volume_change(*_, t=tank):
            if entries[f"{t}_DIS_VOL"].get().strip():
                entries[f"{t}_DIS_DATE"].set(AUTO_DIS_DATE)
                entries[f"{t}_DIS_PORT"].set(AUTO_DIS_PORT)
            else:
                entries[f"{t}_DIS_DATE"].set("")
                entries[f"{t}_DIS_PORT"].set("")

        dis_vol.trace_add("write", on_dis_volume_change)

    # ================= SAVE =================
    def save():
        result = html

        for k, v in entries.items():
            value = v.get().strip()
            if not value:
                value = "----"

            result = result.replace(f"{{{{{k}}}}}", value)

         # --- уникальное имя файла ---
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"bwts_operation_report_{timestamp}.html"
        output_path = OUTPUT_PATH.parent / filename

        output_path.write_text(result, encoding="utf-8")
        webbrowser.open(output_path.as_uri())

        OUTPUT_PATH.write_text(result, encoding="utf-8")
        webbrowser.open(OUTPUT_PATH.as_uri())
    ttk.Button(
    content,
        text="IMO Guidelines & Responsible Officer",
        command=open_footer_dialog,
        width=45
    ).grid(row=6, column=0, pady=10)
    ttk.Button(
        content,
        text="Сохранить и открыть HTML",
        command=save,
        width=40
    ).grid(row=5, column=0, pady=20)

    root.mainloop()


if __name__ == "__main__":
    run_gui()
