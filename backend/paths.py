"""Installed application resources and writable catalogue state."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("PRICESCOUT_DATA_DIR", ROOT / "data"))
SHARED = ROOT / "shared"
