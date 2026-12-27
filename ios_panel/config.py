# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
VERSION = "11.65.0"
ENVIRONMENT = ROOT / ".venv"
PYTHON = ENVIRONMENT / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
REQUIREMENTS = ROOT / "requirements.txt"
DOCS = "https://doronz88.github.io/pymobiledevice3/11.65"
