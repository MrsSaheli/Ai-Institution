
"""Optional Gemini-powered typed chat using Tara's existing backend tools."""

from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import settings
from app.engine.memory import Session
from app.prompts import PRIMARY_PROMPT
from app.tools import registry as T

GEMINI_API = "https://generativelanguage.googleapis.com/v1beta/models"


def _tools() -> list[dict[str, Any]]:
    declarations = [
        T.SCHEMAS[name]
        for name in T.PRIMARY_TOOLS
    ]
    return [{"functionDeclarations": declarations}]


def _history(s: Session) -> list[dict[str, Any]]:
    contents = []

    for item in s.transcript[-24:]:
        if item["role"] not in ("user", "assistant"):
            continue

        contents.append({
            "role": "user" if item["role"] == "user" else "model",
            "parts": [{"text": item["text"]}],
        })

    return contents


def _chat(contents: list[dict[str, Any]]) -> dict[str, Any]:
    if not settings.gemini_api_key:
        raise RuntimeError("Gemini API key is not configured.")

    model = settings.gemini_model

    response = httpx.post(
        f"{GEMINI_API}/{model}:generateContent",
        timeout=60,
        headers={
            "x-goog-api-key": settings.gemini_api_key,
            "Content-Type": "application/json",
        },
        json={
            "systemInstruction": {
                "parts": [{
                    "text": (
                        PRIMARY_PROMPT
                        + "\n\nKnown student profile: "
                        + json.dumps(
                            {},
                            ensure_ascii=False,
                        )
                    )
                }]
            },
            "contents": contents,
            "tools": _tools(),
            "generationConfig": {
                "temperature": 0.3,
            },
        },
    )

    if response.is_error:
        raise RuntimeError(
            f"Gemini API error {response.status_code}: "
            f"{response.text[:1000]}"
        )

    data = response.json()
    candidates = data.get("candidates", [])

    if not candidates:
        raise RuntimeError(
            f"Gemini returned no candidates: {json.dumps(data)[:1000]}"
        )

    return candidates[0].get("content", {})


def handle_message_llm(s: Session, text: str) -> dict[str, Any]:
    from app.engine.counsellor import analyse

    s.add("user", text)

    before = len(s.tool_calls)
    analysis = analyse(s, text)

    contents = _history(s)
    used_tools: list[str] = []

    reply = ""

    for _ in range(6):
        model_content = _chat(contents)
        parts = model_content.get("parts", [])

        function_calls = [
            part["functionCall"]
            for part in parts
            if "functionCall" in part
        ]

        if not function_calls:
            reply = " ".join(
                part["text"]
                for part in parts
                if isinstance(part.get("text"), str)
            ).strip()
            break

        # Preserve the complete model response, including any thought signatures.
        contents.append(model_content)

        function_responses = []

        for call in function_calls:
            name = call["name"]
            arguments = call.get("args") or {}

            if name not in T.TOOLS:
                result = {
                    "ok": False,
                    "error": f"Unknown backend tool: {name}",
                }
            else:
                result = T.run(s, name, arguments)
                used_tools.append(name)

            function_responses.append({
                "functionResponse": {
                    "name": name,
                    "response": result,
                }
            })

        contents.append({
            "role": "user",
            "parts": function_responses,
        })

    if not reply:
        reply = (
            "I'm sorry, I couldn't complete that request just now. "
            "Please try again."
        )

    s.add("assistant", reply)
    T.run(s, "save_conversation", {})

    return {
        "session_id": s.id,
        "replies": [{"agent": "primary", "text": reply}],
        "current_agent": "primary",
        "intents": analysis["intents"],
        "underlying": analysis["underlying"],
        "trees": analysis["trees"],
        "tools_used": used_tools + [
            c["tool"]
            for c in s.tool_calls[before:]
            if c["tool"] not in used_tools
        ],
        "escalation": None,
        "decision_path": [
            "Tara Gemini LLM mode",
            "Backend tools executed by FastAPI",
        ],
        "profile": s.profile.known(),
        "transfer": None,
        "specialist_case": s.specialist_case,
    }
