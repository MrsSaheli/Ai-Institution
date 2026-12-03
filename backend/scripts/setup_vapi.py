"""Create/update one Vapi assistant (Tara) with all backend tools.

Run from backend/:
  VAPI_PRIVATE_KEY=... VAPI_WEBHOOK_SECRET=... python scripts/setup_vapi.py --server-url https://YOUR-API.onrender.com
Use --dry-run to write the JSON definitions without calling Vapi.

The script reuses function tools by name, creates or updates a single Tara assistant,
attaches all registered backend tools, and never creates a specialist assistant or squad.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys

import httpx

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from app.prompts import PRIMARY_PROMPT  # noqa: E402
from app.tools.registry import TOOLS, SCHEMAS  # noqa: E402

API = "https://api.vapi.ai"
OUT = pathlib.Path(__file__).resolve().parents[2] / "vapi"
ASSISTANT_NAME = "Tara - Adamas Admission Counsellor"
VOICE_ID = "Neha"


def function_tool(name: str, server_url: str, secret: str | None) -> dict:
    server: dict = {"url": f"{server_url}/api/vapi/tools", "timeoutSeconds": 20}
    if secret:
        server["headers"] = {"x-vapi-secret": secret}
    return {
        "type": "function",
        "async": False,
        "function": SCHEMAS[name],
        "server": server,
        "messages": [{"type": "request-start", "blocking": False, "content": ""}],
    }


def assistant_payload(tool_ids: list[str], server_url: str, secret: str | None) -> dict:
    server: dict = {"url": f"{server_url}/api/vapi/events"}
    if secret:
        server["headers"] = {"x-vapi-secret": secret}
    first = (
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
            "messages": [{"role": "system", "content": PRIMARY_PROMPT}],
            "toolIds": tool_ids,
            "tools": [],
        },
        "voice": {"provider": "vapi", "voiceId": VOICE_ID},
        "transcriber": {"provider": "deepgram", "model": "nova-3", "language": "multi"},
        "firstMessageMode": "assistant-speaks-first",
        "firstMessage": first,
        "server": server,
        "serverMessages": ["end-of-call-report", "status-update", "transcript", "tool-calls"],
        "maxDurationSeconds": 900,
        "backgroundDenoisingEnabled": True,
        "startSpeakingPlan": {"waitSeconds": 0.4},
        "stopSpeakingPlan": {"numWords": 2},
        "analysisPlan": {"summaryPlan": {"enabled": True}},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--server-url", required=True, help="Public FastAPI base URL")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    server_url = args.server_url.rstrip("/")
    secret = os.getenv("VAPI_WEBHOOK_SECRET")
    key = os.getenv("VAPI_PRIVATE_KEY")

    OUT.mkdir(exist_ok=True)
    names = sorted(TOOLS)
    tool_bodies = {name: function_tool(name, server_url, secret) for name in names}

    if args.dry_run or not key:
        (OUT / "tools.json").write_text(json.dumps(list(tool_bodies.values()), indent=2))
        (OUT / "primary_assistant.json").write_text(
            json.dumps(assistant_payload([f"<id of {name}>" for name in names], server_url, secret), indent=2)
        )
        print(f"Wrote one-assistant definitions to {OUT}")
        if not key:
            print("VAPI_PRIVATE_KEY not set; no API changes were made.")
        return

    headers = {"Authorization": f"Bearer {key}"}
    with httpx.Client(base_url=API, headers=headers, timeout=30) as client:
        listed = client.get("/tool", params={"limit": 200})
        listed.raise_for_status()
        existing_tools = {
            item.get("function", {}).get("name"): item["id"]
            for item in listed.json()
            if item.get("type") == "function" and item.get("function", {}).get("name")
        }

        tool_ids: dict[str, str] = {}
        for name, payload in tool_bodies.items():
            if name in existing_tools:
                response = client.patch(
                    f"/tool/{existing_tools[name]}",
                    json={key: value for key, value in payload.items() if key != "type"},
                )
            else:
                response = client.post("/tool", json=payload)
            response.raise_for_status()
            tool_ids[name] = response.json()["id"]
            print(f"tool {name}: {tool_ids[name]}")

        assistant_list = client.get("/assistant", params={"limit": 200})
        assistant_list.raise_for_status()
        existing_assistant = next(
            (item for item in assistant_list.json() if item.get("name") == ASSISTANT_NAME),
            None,
        )
        payload = assistant_payload([tool_ids[name] for name in names], server_url, secret)
        if existing_assistant:
            response = client.patch(f"/assistant/{existing_assistant['id']}", json=payload)
        else:
            response = client.post("/assistant", json=payload)
        response.raise_for_status()
        assistant_id = response.json()["id"]

    print("\nSingle assistant ready. Add/update this backend variable:")
    print(f"VAPI_PRIMARY_ASSISTANT_ID={assistant_id}")
    print("No Squad ID or specialist assistant is used.")


if __name__ == "__main__":
    main()
