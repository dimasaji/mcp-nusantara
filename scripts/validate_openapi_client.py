#!/usr/bin/env python3
"""Validate front-end hand-written Zod client types against backend OpenAPI schema.

Contract NUS-V1-FS-CONTRACT-002 Section 5 / G7: "OpenAPI-typed API client".
The front-end (control-plane/src/api.ts) maintains hand-written Zod schemas that
must stay in sync with the backend OpenAPI schema emitted by app.main. This script
loads /openapi.json from a running backend and asserts that the key chat schemas
the front-end depends on are present and compatible.

Usage (backend must be running on http://127.0.0.1:8000):
    python scripts/validate_openapi_client.py
    python scripts/validate_openapi_client.py --base-url http://127.0.0.1:8000
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from typing import Any


def fetch_openapi(base_url: str) -> dict[str, Any]:
    url = base_url.rstrip("/") + "/openapi.json"
    with urllib.request.urlopen(url, timeout=15) as response:
        if response.status != 200:
            raise RuntimeError(f"OpenAPI schema unavailable (HTTP {response.status})")
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate front-end client types vs OpenAPI")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000",
                        help="Backend base URL (default http://127.0.0.1:8000)")
    args = parser.parse_args()

    failures: list[str] = []

    try:
        schema = fetch_openapi(args.base_url)
    except Exception as exc:  # noqa: BLE001
        print(f"OPENAPI_CLIENT_VALIDATION: BLOCKED — cannot fetch OpenAPI schema: {exc}")
        print("  Start the backend (uvicorn app.main:app) and re-run.")
        return 1

    paths = schema.get("paths", {})
    schemas = schema.get("components", {}).get("schemas", {})

    # 1. /v1/chat must be registered with a request body schema (ChatRequest).
    chat_path = paths.get("/v1/chat")
    if not chat_path:
        failures.append("/v1/chat path missing from OpenAPI schema")
    else:
        post_op = chat_path.get("post")
        if not post_op:
            failures.append("/v1/chat POST operation missing from OpenAPI schema")
        else:
            req_body = post_op.get("requestBody", {})
            content = req_body.get("content", {})
            json_media = content.get("application/json", {})
            schema_ref = json_media.get("schema", {})
            ref = schema_ref.get("$ref", "")
            if ref != "#/components/schemas/ChatRequest":
                failures.append(f"/v1/chat request body schema is {ref!r}, expected ChatRequest")

    # 2. Front-end PublicChatSchema (api.ts:124) depends on these response fields.
    #    OpenAPI does not declare a dedicated ChatResponse schema; verify the
    #    operation declares a 200 response with application/json content so the
    #    front-end contract is at least documented.
    if chat_path:
        post_op = chat_path.get("post", {})
        responses = post_op.get("responses", {})
        resp_200 = responses.get("200", {})
        if not resp_200:
            failures.append("/v1/chat POST 200 response missing from OpenAPI schema")
        else:
            resp_content = resp_200.get("content", {})
            if "application/json" not in resp_content:
                failures.append("/v1/chat POST 200 response lacks application/json content")

    # 3. Schemas the front-end depends on must exist in OpenAPI.
    required_schemas = ["ChatRequest"]
    for name in required_schemas:
        if name not in schemas:
            failures.append(f"OpenAPI schema '{name}' missing (front-end depends on it)")

    # 4. ChatRequest must declare the fields front-end sends (api.ts:153-154).
    chat_req = schemas.get("ChatRequest", {})
    chat_req_props = chat_req.get("properties", {})
    for field in ("user_input", "session_id", "request_id"):
        if field not in chat_req_props:
            failures.append(f"ChatRequest property '{field}' missing from OpenAPI schema")

    # Report.
    print(f"OPENAPI_CLIENT_VALIDATION: base_url={args.base_url}")
    print(f"  paths={len(paths)} schemas={len(schemas)}")
    if failures:
        print("OPENAPI_CLIENT_VALIDATION: FAIL")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("OPENAPI_CLIENT_VALIDATION: PASS — /v1/chat request schema present and "
          "front-end depended schemas exist in OpenAPI.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
