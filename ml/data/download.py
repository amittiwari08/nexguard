"""Download the raw UNSW-NB15 CSVs and verify them against pinned checksums.

Run from the repository root: python -m ml.data.download
"""

import hashlib
import json
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ml.data.paths import raw_dir

SOURCES = Path(__file__).with_name("sources.json")
CHUNK_BYTES = 1024 * 1024


def file_digest(path: Path, algorithm: str) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def matches(path: Path, expected: dict) -> bool:
    """Check size first, because it is much cheaper than hashing."""
    return (
        path.stat().st_size == expected["size"]
        and file_digest(path, "md5") == expected["md5"]
        and (
            "sha256" not in expected
            or file_digest(path, "sha256") == expected["sha256"]
        )
    )


def fetch(
    expected: dict, url: str, folder: Path, opener: Callable = urllib.request.urlopen
) -> Path:
    """Download one file unless a verified copy exists.

    Data goes to a .part file that is renamed only after verification, so an
    interrupted download can never be mistaken for a complete one.
    """
    target = folder / expected["name"]
    if target.exists():
        if matches(target, expected):
            print(f"verified {target.name}", flush=True)
            return target
        raise ValueError(f"{target} exists but fails verification; inspect it first.")

    partial = target.with_name(target.name + ".part")
    with opener(url, timeout=60) as response, partial.open("wb") as output:
        while chunk := response.read(CHUNK_BYTES):
            output.write(chunk)

    if not matches(partial, expected):
        raise ValueError(f"{partial} does not match the pinned checksum.")
    partial.replace(target)
    print(f"downloaded {target.name}", flush=True)
    return target


def main() -> None:
    source = json.loads(SOURCES.read_text(encoding="utf-8"))
    folder = raw_dir()
    folder.mkdir(parents=True, exist_ok=True)
    record = source["mirror"].rsplit("/", 1)[1]

    def download(expected: dict) -> Path:
        name = expected["name"]
        return fetch(
            expected,
            f"https://zenodo.org/api/records/{record}/files/{name}/content",
            folder,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        for path in pool.map(download, source["files"]):
            print(f"  sha256 {file_digest(path, 'sha256')}  {path.name}", flush=True)


if __name__ == "__main__":
    main()
