from pathlib import Path
import webbrowser
import sys

# -------------------------------------------------
# Пути
# -------------------------------------------------


if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = BASE_DIR /"data"/ "04_templates" / "bwts_operation_report.html"

# -------------------------------------------------
# Запуск
# -------------------------------------------------

def main():
    if not TEMPLATE_PATH.exists():
        print("❌ Шаблон не найден:")
        print(TEMPLATE_PATH)
        sys.exit(1)

    print("✅ Открываю шаблон:")
    print(TEMPLATE_PATH)

    webbrowser.open(TEMPLATE_PATH.as_uri())


if __name__ == "__main__":
    main()
