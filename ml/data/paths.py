"""Where datasets live. Kept outside the repository, which may be cloud-synced."""

import os
from pathlib import Path


def data_dir() -> Path:
    """Return NEXGUARD_DATA_DIR, or ~/nexguard-data when it is not set."""
    configured = os.environ.get("NEXGUARD_DATA_DIR")
    return Path(configured) if configured else Path.home() / "nexguard-data"


def raw_dir() -> Path:
    return data_dir() / "raw" / "unsw-nb15"
