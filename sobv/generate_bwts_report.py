from __future__ import annotations

import sqlite3
import sys
import os
import subprocess
import webbrowser
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, messagebox

# ===== ReportLab =====
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# -------------------------------------------------
# Пути
# -------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data/02_app_db/ballast_app.db"
TEMPLATE_PATH = BASE_DIR / "data/04_templates/bwts_operation_log.html"

REPORT_DIR = BASE_DIR / "reports"
HTML_PATH = REPORT_DIR / "bwts_report.html"
PDF_PATH = REPORT_DIR / "bwts_report.pdf"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

# -------------------------------------------------
# БД
# -------------------------------------------------

def list_available_periods():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    rows = cur.execute("""
        SELECT DISTINCT substr(start_operation,1,7)
        FROM work_sessions
        WHERE start_operation IS NOT NULL
        ORDER BY 1
    """).fetchall()
    conn.close()
    return [r[0] for r in rows if r and r[0]]


def load_sessions_range(start_ym: str, end_ym: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    rows = cur.execute("""
        SELECT
            start_operation,
            stop_operation,
            process_type,
            volume_m3,
            ch7_min,
            ch7_max,
            ch0_min,
            ch0_max,
            location,
            notes
        FROM work_sessions
        WHERE substr(start_operation,1,7) BETWEEN ? AND ?
        ORDER BY start_operation
    """, (start_ym, end_ym)).fetchall()
    conn.close()
    return rows

# -------------------------------------------------
# Утилиты
# -------------------------------------------------

def duration_hhmm(start: str, stop: str) -> str:
    fmt = "%Y-%m-%d %H:%M"
    d = datetime.strptime(stop, fmt) - datetime.strptime(start, fmt)
    m = int(d.total_seconds() // 60)
    return f"{m//60:02d}:{m%60:02d}"


def fmt_range(a, b):
    if a is None or b is None:
        return "—"
    return f"{a} – {b}"

# -------------------------------------------------
# HTML
# -------------------------------------------------

def generate_html(rows):
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    out = []

    for r in rows:
        start, stop, proc, vol, ch7min, ch7max, ch0min, ch0max, loc, notes = r
        out.append(f"""
        <tr>
            <td>{start[:10]}</td>
            <td>{loc or "—"}</td>
            <td>{proc}</td>
            <td>{start} – {stop}</td>
            <td>{duration_hhmm(start, stop)}</td>
            <td>{vol or "—"}</td>
            <td>{fmt_range(ch7min, ch7max)}</td>
            <td>{fmt_range(ch0min, ch0max)}</td>
            <td>{notes or ""}</td>
        </tr>
        """)

    html = template.replace(
        "<!-- ОДНА СТРОКА = ОДНА ОПЕРАЦИЯ -->",
        "\n".join(out)
    )

    HTML_PATH.write_text(html, encoding="utf-8")

# -------------------------------------------------
# PDF
# -------------------------------------------------

def generate_pdf(rows, title: str):
    # --- Шрифт с кириллицей ---
    font_path = (
        BASE_DIR / "data/04_templates/fonts/DejaVuSans.ttf"
    )

    if not font_path.exists():
        messagebox.showerror(
            "Ошибка",
            "Не найден шрифт DejaVuSans.ttf\n"
            "Положи файл в data/04_templates/fonts/"
        )
        return

    pdfmetrics.registerFont(TTFont("DejaVu", str(font_path)))

    styles = getSampleStyleSheet()
    for k in styles.byName:
        styles[k].fontName = "DejaVu"

    styles["Normal"].fontSize = 7
    styles["Normal"].leading = 9
    styles["Title"].fontSize = 14

    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=landscape(A4),
        leftMargin=18,
        rightMargin=18,
        topMargin=18,
        bottomMargin=18,
    )

    elements = [
        Paragraph(title, styles["Title"]),
        Paragraph("<br/>", styles["Normal"]),
    ]

    header = [
        "Дата",
        "Место работы СОБВ",
        "Режим работы",
        "Начало – Окончание",
        "Длит. (ч:м)",
        "Балласт (м³)",
        "Доза УФ (mJ/cm²)",
        "Нагрузка (kW)",
        "Примечания",
    ]

    data = [[Paragraph(h, styles["Normal"]) for h in header]]

    for r in rows:
        start, stop, proc, vol, ch7min, ch7max, ch0min, ch0max, loc, notes = r
        data.append([
            start[:10],
            loc or "—",
            proc,
            f"{start} – {stop}",
            duration_hhmm(start, stop),
            str(vol) if vol else "—",
            fmt_range(ch7min, ch7max),
            fmt_range(ch0min, ch0max),
            notes or "",
        ])

    col_widths = [55, 95, 85, 150, 45, 55, 85, 75, 240]

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("GRID", (0,0), (-1,-1), 0.5, colors.black),
        ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
        ("ALIGN", (0,0), (-1,0), "CENTER"),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("FONTSIZE", (0,0), (-1,-1), 7),
        ("LEFTPADDING", (0,0), (-1,-1), 4),
        ("RIGHTPADDING", (0,0), (-1,-1), 4),
    ]))

    elements.append(table)
    doc.build(elements)

# -------------------------------------------------
# Печать
# -------------------------------------------------

def print_pdf():
    if not PDF_PATH.exists():
        messagebox.showwarning("Ошибка", "Сначала сформируй PDF")
        return

    if sys.platform == "darwin":
        subprocess.run(["open", str(PDF_PATH)])
    elif sys.platform.startswith("win"):
        os.startfile(str(PDF_PATH), "print")
    else:
        messagebox.showwarning("Печать", "Печать не поддерживается")

# -------------------------------------------------
# GUI
# -------------------------------------------------

def run_gui():
    periods = list_available_periods()
    if not periods:
        messagebox.showerror("Ошибка", "В БД нет данных")
        return

    root = tk.Tk()
    root.title("BWTS Report")
    root.geometry("520x360")
    root.resizable(False, False)

    ttk.Label(root, text="Начало периода (YYYY-MM)").pack(pady=(15,5))
    start_var = tk.StringVar(value=periods[0])
    ttk.Combobox(root, values=periods, textvariable=start_var, state="readonly").pack()

    ttk.Label(root, text="Конец периода (YYYY-MM)").pack(pady=(10,5))
    end_var = tk.StringVar(value=periods[-1])
    ttk.Combobox(root, values=periods, textvariable=end_var, state="readonly").pack()

    def get_rows():
        s, e = start_var.get(), end_var.get()
        if s > e:
            messagebox.showwarning("Ошибка", "Начало позже конца")
            return None
        rows = load_sessions_range(s, e)
        if not rows:
            messagebox.showwarning("Нет данных", "Нет данных за период")
            return None
        return rows, s, e

    ttk.Button(
        root, text="Сформировать HTML",
        command=lambda: (
            generate_html(get_rows()[0]),
            webbrowser.open(HTML_PATH.as_uri())
        ) if get_rows() else None,
        width=30
    ).pack(pady=10)

    ttk.Button(
        root, text="Экспорт в PDF",
        command=lambda: (
            generate_pdf(get_rows()[0], f"BWTS OPERATION LOG {get_rows()[1]} – {get_rows()[2]}"),
            webbrowser.open(PDF_PATH.as_uri())
        ) if get_rows() else None,
        width=30
    ).pack(pady=5)

    ttk.Button(root, text="Печать", command=print_pdf, width=30).pack(pady=5)

    root.mainloop()

# -------------------------------------------------

if __name__ == "__main__":
    run_gui()
