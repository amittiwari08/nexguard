"""NexGuard API.

The API shares its feature cleaning and explanations with the training code, so
both must treat a flow identically. That code is the "ml" package at the root of
the repository, which is not on Python's path when the API starts in its own folder.
"""

import sys
from pathlib import Path

REPOSITORY_ROOT = str(Path(__file__).resolve().parents[3])
if REPOSITORY_ROOT not in sys.path:
    sys.path.append(REPOSITORY_ROOT)
