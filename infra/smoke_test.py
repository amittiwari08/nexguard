"""Check a running NexGuard stack from outside, using only the standard library.

It stores one verdict, so run it against a test stack and not your own history.
"""

import argparse
import json
from urllib.request import Request, urlopen

ORIGIN = "http://localhost:3000"


def get(url: str, body: dict | None = None):
    data = None if body is None else json.dumps(body).encode()
    headers = {"Content-Type": "application/json", "Origin": ORIGIN}
    with urlopen(Request(url, data, headers), timeout=30) as response:
        return response.headers, response.read()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--web", default="http://127.0.0.1:3000")
    parser.add_argument(
        "--expect-stored", type=int, help="only check that this many verdicts exist"
    )
    options = parser.parse_args()
    summary = f"{options.api}/api/v1/detections/summary"

    if options.expect_stored is not None:
        flows = json.loads(get(summary)[1])["flows"]
        assert flows == options.expect_stored, f"{flows} verdicts are stored"
        print(f"{flows} stored verdicts found")
        return

    headers, _ = get(f"{options.api}/api/v1/health")
    assert headers["Access-Control-Allow-Origin"] == ORIGIN, "CORS is not set up"
    for page in ("", "live", "history"):
        assert b"NexGuard" in get(f"{options.web}/{page}")[1], f"/{page} is wrong"

    before = json.loads(get(summary)[1])["flows"]
    schema = json.loads(get(f"{options.api}/openapi.json")[1])
    flow = schema["components"]["schemas"]["FlowFeatures"]["example"]
    verdict = json.loads(get(f"{options.api}/api/v1/predict", flow)[1])
    assert verdict["stored"] is True, "the verdict was not stored"
    assert json.loads(get(summary)[1])["flows"] == before + 1
    print("Web, API and database work together")


if __name__ == "__main__":
    main()
