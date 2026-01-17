from __future__ import annotations

import subprocess
import sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog
# -------------------------------------------------
# ПУТИ
# -------------------------------------------------

import os

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.environ["APPDATA"]) / "BWTS"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent


# -------------------------------------------------
# ПРОВЕРКА
# -------------------------------------------------
def ask_report_file() -> Path | None:
    root = tk.Tk()
    root.withdraw()  # не показываем главное окно

    file_path = filedialog.askopenfilename(
        title="Выберите BWTS отчёт",
        initialdir=BASE_DIR / "data/05_reports",
        filetypes=[
            ("HTML reports", "*.html"),
            ("All files", "*.*"),
        ],
    )

    root.destroy()

    if not file_path:
        return None

    return Path(file_path)

# -------------------------------------------------
# ОТКРЫТИЕ ДЛЯ ПРЕДПРОСМОТРА
# -------------------------------------------------
def open_for_preview(path: Path):
    print("📄 Открытие отчёта для просмотра:")
    print(path)

    if sys.platform == "darwin":  # macOS
        subprocess.run(["open", str(path)], check=False)

    elif sys.platform.startswith("win"):  # Windows
        subprocess.run(["cmd", "/c", "start", str(path)], check=False)

    else:  # Linux
        subprocess.run(["xdg-open", str(path)], check=False)


# -------------------------------------------------
# ТОЧКА ВХОДА
# -------------------------------------------------
def main():
    report_path = ask_report_file()

    if not report_path:
        print("⚠️ Файл не выбран. Выход.")
        sys.exit(0)

    if not report_path.exists():
        print("❌ Файл не найден:")
        print(report_path)
        sys.exit(1)

    open_for_preview(report_path)

    print()
    print("ℹ️ Дальше действия выполняет пользователь:")
    print(" - Ctrl/Cmd + P → Печать")
    print(" - или «Сохранить в PDF»")
    print()
    print("✅ Скрипт завершён")


if __name__ == "__main__":
    main()
