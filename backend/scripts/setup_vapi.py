
"""Create/update one Vapi assistant (Tara) with all backend tools.

Run from backend/:

PowerShell:
    $env:VAPI_PRIVATE_KEY="YOUR_VAPI_PRIVATE_KEY"
    $env:VAPI_WEBHOOK_SECRET="YOUR_RENDER_WEBHOOK_SECRET"
    python scripts/setup_vapi.py --server-url https://adamas-counsellor-api.onrender.com

Dry run:
    python scripts/setup_vapi.py --server-url https://adamas-counsellor-api.onrender.com --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys

import httpx

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.prompts import PRIMARY_PROMPT
from app.tools.registry import TOOLS, SCHEMAS

API = "https://api.vapi.ai"
OUT = pathlib.Path(__file__).resolve().parents[2] / "vapi"

ASSISTANT_NAME = "Tara - Adamas Admission Counsellor"
VOICE_PROVIDER = "11labs"
# Vapi retired its legacy Neha voice on 2026-03-01. This is its documented default replacement.
VOICE_ID = "Lw21wLjWqPPaL3TcYWek"


def redact_payload(value: object) -> object:
    """Return a JSON-safe copy with credentials and secret values redacted."""

    sensitive_parts = (
        "secret",
        "token",
        "api_key",
        "apikey",
        "authorization",
        "password",
        "credential",
    )

    if isinstance(value, dict):
        return {
            key: (
                "<REDACTED>"
                if any(part in str(key).casefold() for part in sensitive_parts)
                else redact_payload(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_payload(item) for item in value]
    return value


def check_response(
    response: httpx.Response,
    action: str,
    request_payload: dict | None = None,
) -> None:
    """Print actionable, credential-redacted diagnostics for Vapi API errors."""

    if response.is_error:
        print("\n" + "=" * 65)
        print("VAPI REQUEST FAILED")
        print("ACTION:", action)
        print("HTTP STATUS:", response.status_code)
        print("URL:", response.request.url)
        print("VAPI RESPONSE BODY:")
        print(response.text or "<empty response body>")

        if request_payload is not None:
            print("REQUEST PAYLOAD (secrets redacted):")
            print(json.dumps(redact_payload(request_payload), indent=2))

        print("=" * 65)
        raise SystemExit(
            f"Error: Vapi rejected '{action}' with HTTP {response.status_code}."
        )


def function_tool(
    name: str,
    server_url: str,
    secret: str | None,
) -> dict:

    server = {
        "url": f"{server_url}/api/vapi/tools",
        "timeoutSeconds": 20,
    }

    if secret:
        server["headers"] = {
            "x-vapi-secret": secret,
        }

    return {
        "type": "function",
        "async": False,
        "function": SCHEMAS[name],
        "server": server,
        "messages": [
            {
                "type": "request-start",
                "blocking": False,
                "content": "",
            }
        ],
    }


def assistant_payload(
    tool_ids: list[str],
    server_url: str,
    secret: str | None,
) -> dict:

    server = {
        "url": f"{server_url}/api/vapi/events",
    }

    if secret:
        server["headers"] = {
            "x-vapi-secret": secret,
        }

    first_message = (
        "Hello! I'm Tara, the AI admission counsellor for Adamas University. "
        "I can help with courses, eligibility, fees, scholarships and admissions. "
        "Are you a student or a parent, and what would you like help with?"
    )

    return {
        "name": ASSISTANT_NAME,

        "model": {
            "provider": "openai",
            "model": "gpt-4o-mini",
            "temperature": 0.3,
            "messages": [
                {
                    "role": "system",
                    "content": PRIMARY_PROMPT,
                }
            ],
            "toolIds": tool_ids,
            "tools": [],
        },

        "voice": {
            "provider": VOICE_PROVIDER,
            "voiceId": VOICE_ID,
        },

        "transcriber": {
            "provider": "deepgram",
            "model": "nova-3",
            "language": "multi",
        },

        "firstMessageMode": "assistant-speaks-first",
        "firstMessage": first_message,

        "server": server,

        "serverMessages": [
            "end-of-call-report",
            "status-update",
            "transcript",
            "tool-calls",
        ],

        "maxDurationSeconds": 900,
        "backgroundSpeechDenoisingPlan": {
            "smartDenoisingPlan": {
                "enabled": True,
            }
        },

        "startSpeakingPlan": {
            "waitSeconds": 0.4,
        },

        "stopSpeakingPlan": {
            "numWords": 2,
        },

        "analysisPlan": {
            "summaryPlan": {
                "enabled": True,
            }
        },
    }


def main() -> None:

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--server-url",
        required=True,
        help="Public FastAPI base URL",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
    )

    args = parser.parse_args()

    server_url = args.server_url.rstrip("/")
    secret = os.getenv("VAPI_WEBHOOK_SECRET")
    private_key = os.getenv("VAPI_PRIVATE_KEY")

    OUT.mkdir(exist_ok=True)

    names = sorted(TOOLS)

    tool_bodies = {
        name: function_tool(name, server_url, secret)
        for name in names
    }

    # Generate JSON only when dry-run is requested or API key is missing.
    if args.dry_run or not private_key:

        (OUT / "tools.json").write_text(
            json.dumps(
                list(tool_bodies.values()),
                indent=2,
            ),
            encoding="utf-8",
        )

        (OUT / "primary_assistant.json").write_text(
            json.dumps(
                assistant_payload(
                    [f"<id of {name}>" for name in names],
                    server_url,
                    secret,
                ),
                indent=2,
            ),
            encoding="utf-8",
        )

        print(f"Backend tools included: {len(names)}")
        print(f"Definitions saved to: {OUT}")

        if not private_key:
            print("VAPI_PRIVATE_KEY is missing.")
            print("No Vapi API changes were made.")

        return

    headers = {
        "Authorization": f"Bearer {private_key}",
    }

    try:

        with httpx.Client(
            base_url=API,
            headers=headers,
            timeout=30,
        ) as client:

            # STEP 1: Fetch existing tools.
            print("\nSTEP 1: Fetching existing Vapi tools...")

            response = client.get(
                "/tool",
                params={"limit": 200},
            )

            check_response(response, "Fetch existing tools")

            existing_tools = {
                item.get("function", {}).get("name"): item["id"]
                for item in response.json()
                if item.get("type") == "function"
                and item.get("function", {}).get("name")
            }

            # STEP 2: Create or update tools.
            print("\nSTEP 2: Synchronizing backend tools...")

            tool_ids: dict[str, str] = {}

            for name, payload in tool_bodies.items():

                if name in existing_tools:

                    response = client.patch(
                        f"/tool/{existing_tools[name]}",
                        json={
                            key: value
                            for key, value in payload.items()
                            if key != "type"
                        },
                    )

                    action = f"Update tool: {name}"

                else:

                    response = client.post(
                        "/tool",
                        json=payload,
                    )

                    action = f"Create tool: {name}"

                check_response(response, action)

                tool_ids[name] = response.json()["id"]

                print(f"OK: {name} -> {tool_ids[name]}")

            # STEP 3: Find existing Tara assistant. Use the largest supported page
            # so a prior Tara record is less likely to be missed and duplicated.
            print("\nSTEP 3: Finding Tara assistant...")

            response = client.get(
                "/assistant",
                params={"limit": 1000},
            )

            check_response(response, "Fetch existing assistants")

            existing_assistant = next(
                (
                    item
                    for item in response.json()
                    if item.get("name") == ASSISTANT_NAME
                ),
                None,
            )

            # STEP 4: Build and save assistant payload.
            payload = assistant_payload(
                [tool_ids[name] for name in names],
                server_url,
                secret,
            )

            (OUT / "primary_assistant.json").write_text(
                json.dumps(payload, indent=2),
                encoding="utf-8",
            )

            # STEP 5: Create or update Tara.
            if existing_assistant:

                assistant_id = existing_assistant["id"]

                print(
                    f"\nSTEP 4: Updating existing Tara: {assistant_id}"
                )

                response = client.patch(
                    f"/assistant/{assistant_id}",
                    json=payload,
                )

                action = "Update Tara assistant"

            else:

                print("\nSTEP 4: Creating Tara assistant...")

                response = client.post(
                    "/assistant",
                    json=payload,
                )

                action = "Create Tara assistant"

            check_response(response, action, request_payload=payload)

            assistant_id = response.json()["id"]

            print("\n" + "=" * 65)
            print("TARA SYNCHRONIZATION SUCCESSFUL")
            print("=" * 65)

            print("Assistant name:", ASSISTANT_NAME)
            print("Assistant ID:", assistant_id)
            print("Tools attached:", len(tool_ids))

            print("\nUpdate this Render environment variable:")
            print(f"VAPI_PRIMARY_ASSISTANT_ID={assistant_id}")

            print("\nNo Squad or specialist assistant was created.")
            print("=" * 65)

    except httpx.RequestError as exc:
        print("\nNETWORK ERROR:")
        print(str(exc))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
