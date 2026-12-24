import hashlib
import io

import pytest

from ml.data.download import fetch

CONTENT = b"synthetic test content"
EXPECTED = {
    "name": "a.csv",
    "size": len(CONTENT),
    "md5": hashlib.md5(CONTENT).hexdigest(),
}


def serve(content):
    return lambda url, timeout: io.BytesIO(content)


def test_verified_file_is_saved_and_reused(tmp_path):
    path = fetch(EXPECTED, "url", tmp_path, serve(CONTENT))
    assert path.read_bytes() == CONTENT
    # The second call must not touch the network: an empty reply would fail.
    assert fetch(EXPECTED, "url", tmp_path, serve(b"")) == path


@pytest.mark.parametrize("content", [b"truncated", b"SYNTHETIC test content"])
def test_wrong_content_never_reaches_the_final_name(tmp_path, content):
    with pytest.raises(ValueError, match="checksum"):
        fetch(EXPECTED, "url", tmp_path, serve(content))
    assert not (tmp_path / "a.csv").exists()


def test_existing_bad_file_is_not_overwritten(tmp_path):
    (tmp_path / "a.csv").write_bytes(b"something else")
    with pytest.raises(ValueError, match="fails verification"):
        fetch(EXPECTED, "url", tmp_path, serve(CONTENT))
    assert (tmp_path / "a.csv").read_bytes() == b"something else"
