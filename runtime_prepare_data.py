import os
import sys
import shutil
from pathlib import Path

APP_NAME = "BWTS"

if getattr(sys, "frozen", False):
    base_dir = Path(sys._MEIPASS)
    bundled_data = base_dir / "data"

    target_root = Path(os.environ.get("APPDATA", base_dir)) / APP_NAME
    target_data = target_root / "data"

    if not target_data.exists():
        shutil.copytree(bundled_data, target_data)

    os.chdir(target_root)
