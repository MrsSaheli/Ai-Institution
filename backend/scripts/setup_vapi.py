
"""Create/update one Vapi assistant (Tara) with all backend tools.

Run from backend/:
    $env:VAPI_PRIVATE_KEY="..."
    $env:VAPI_WEBHOOK_SECRET="..."
    python scripts/setup_vapi.py --server-url https://adamas-counsellor-api.onrender.com

Use --dry-run to write JSON definitions without calling Vapi.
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
VOICE_ID = "Neha"


def check_response(response: httpx.Response, action: str) -> None:
    """Display useful Vapi error details instead of a generic traceback."""

    if response.is_error:
        print("\n" + "=" * 60)
        print(f"VAPI REQUEST FAILED: {action}")
        print("HTTP STATUS:", response.status_code)
        print("ENDPOINT:", response.request.url)
        print("RESPONSE BODY:")
        try:
            print(json.dumps(response.json(), indent=2))
        except Exception:
            print(response.text)

        print("=" * 60)
        raise RuntimeError(f"Vapi rejected the request: {action}")


def function_tool(name: str, server_url: str, secret: str | None) -> dict:
    server = {
        "url": f"{server_url}/api/vapi/tools",
        "timeoutSeconds": 20,
    }

    if secret:
        server["headers"] = {"x-vapi-secret": secret}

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

    server = {"url": f"{server_url}/api/vapi/events"}

    if secret:
        server["headers"] = {"x-vapi-secret": secret}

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
            "provider": "vapi",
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
        "backgroundDenoisingEnabled": True,
        "startSpeakingPlan": {"waitSeconds": 0.4},
        "stopSpeakingPlan": {"numWords": 2},
        "analysisPlan": {
            "summaryPlan": {"enabled": True}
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
    key = os.getenv("VAPI_PRIVATE_KEY")

    OUT.mkdir(exist_ok=True)

    names = sorted(TOOLS)

    tool_bodies = {
        name: function_tool(name, server_url, secret)
        for name in names
    }

    # Dry run or missing private key
    if args.dry_run or not key:

        (OUT / "tools.json").write_text(
            json.dumps(list(tool_bodies.values()), indent=2),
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

        print(f"Wrote definitions to: {OUT}")

        if not key:
            print("VAPI_PRIVATE_KEY not set. No API changes were made.")

        return

    headers = {
        "Authorization": f"Bearer {key}",
    }

    try:
        with httpx.Client(
            base_url=API,
            headers=headers,
            timeout=30,
        ) as client:

            # 1. Get existing tools
            print("\nFetching existing Vapi tools...")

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

            # 2. Create or update backend tools
            tool_ids = {}

            for name, payload in tool_bodies.items():

                if name in existing_tools:

                    action = f"Update tool: {name}"

                    response = client.patch(
                        f"/tool/{existing_tools[name]}",
                        json={
                            k: v
                            for k, v in payload.items()
                            if k != "type"
                        },
                    )

                else:

                    action = f"Create tool: {name}"

                    response = client.post(
                        "/tool",
                        json=payload,
                    )

                check_response(response, action)

                tool_ids[name] = response.json()["id"]

                print(f"OK tool {name}: {tool_ids[name]}")

            # 3. Find existing Tara assistant
            print("\nFetching existing assistants...")

            response = client.get(
                "/assistant",
                params={"limit": 200},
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

            # 4. Build assistant configuration
            payload = assistant_payload(
                [tool_ids[name] for name in names],
                server_url,
                secret,
            )

            # Save payload locally for inspection
            (OUT / "primary_assistant.json").write_text(
                json.dumps(payload, indent=2),
                encoding="utf-8",
            )

            # 5. Create or update Tara
            if existing_assistant:

                assistant_id = existing_assistant["id"]

                print(f"\nUpdating existing assistant: {assistant_id}")

                response = client.patch(
                    f"/assistant/{assistant_id}",
                    json=payload,
                )

                action = "Update Tara assistant"

            else:

                print("\nCreating Tara assistant...")

                response = client.post(
                    "/assistant",
                    json=payload,
                )

                action = "Create Tara assistant"

            check_response(response, action)

            assistant_id = response.json()["id"]

            print("\n" + "=" * 60)
            print("SUCCESS: TARA ASSISTANT SYNCHRONIZED")
            print("=" * 60)

            print(f"Assistant ID: {assistant_id}")
            print(f"Tools attached: {len(tool_ids)}")
            print("\nAdd/update this Render environment variable:")
            print(f"VAPI_PRIMARY_ASSISTANT_ID={assistant_id}")

            print("\nNo Squad or specialist assistant was created.")

    except httpx.RequestError as exc:
        print("\nNETWORK ERROR:", str(exc))
        raise

    except RuntimeError as exc:
        print("\nSETUP STOPPED:", str(exc))
        raise


if __name__ == "__main__":
    main()
