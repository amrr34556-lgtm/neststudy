"""One-command post-deploy smoke test for StudyNest API and Web."""

from __future__ import annotations

import os
import sys

import httpx


def main() -> int:
    api_base = os.environ.get("SMOKE_API_BASE_URL", "http://localhost:8000").rstrip("/")
    web_base = os.environ.get("SMOKE_WEB_BASE_URL")

    with httpx.Client(timeout=10.0) as client:
        for path in ["/healthz", "/readyz", "/api/v1/info"]:
            resp = client.get(f"{api_base}{path}")
            print(f"API {path} -> {resp.status_code}")
            if resp.status_code != 200:
                print(f"FAIL: {path} returned {resp.status_code}")
                return 1

        if web_base:
            for path in ["/", "/features", "/pricing", "/login"]:
                resp = client.get(f"{web_base.rstrip('/')}{path}")
                print(f"WEB {path} -> {resp.status_code}")
                if resp.status_code != 200:
                    print(f"FAIL: web {path} returned {resp.status_code}")
                    return 1

    print("SMOKE CHECK PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
