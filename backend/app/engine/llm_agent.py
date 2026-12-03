"""Optional typed-chat LLM mode using the same single Tara assistant and backend tools as Vapi."""

from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import settings
from app.engine.memory import Session
from app.prompts import PRIMARY_PROMPT
from app.tools import registry as T

URL = "https://api.openai.com/v1/chat/completions"


def _tools() -> list[dict[str, Any]]:
    return [{"type": "function", "function": T.SCHEMAS[name]} for name in T.PRIMARY_TOOLS]


def _history(s: Session) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": PRIMARY_PROMPT},
        {"role": "system", "content": "Known student profile: " + json.dumps(s.profile.known())},
    ]
    for item in s.transcript[-24:]:
        if item["role"] in ("user", "assistant"):
            messages.append({"role": item["role"], "content": item["text"]})
    return messages


def _chat(messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
    response = httpx.post(
        URL,
        timeout=45,
        headers={"Authorization": f"Bearer {settings.openai_api_key}"},
        json={"model": settings.openai_model, "messages": messages, "tools": tools, "temperature": 0.3},
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]


def handle_message_llm(s: Session, text: str) -> dict[str, Any]:
    from app.engine.counsellor import analyse

    s.add("user", text)
    before = len(s.tool_calls)
    analysis = analyse(s, text)
    messages = _history(s)
    used_tools: list[str] = []

    for _ in range(6):
        message = _chat(messages, _tools())
        calls = message.get("tool_calls") or []
        if not calls:
            reply = (message.get("content") or "").strip()
            break

        messages.append(message)
        for call in calls:
            name = call["function"]["name"]
            try:
                arguments = json.loads(call["function"].get("arguments") or "{}")
            except (TypeError, ValueError):
                arguments = {}
            result = T.run(s, name, arguments)
            used_tools.append(name)
            messages.append({
                "role": "tool",
                "tool_call_id": call["id"],
                "content": json.dumps(result, default=str)[:4000],
            })
    else:
        reply = "Sorry, I couldn't complete that just now. Please try asking in a different way."

    if not reply:
        reply = "I'm sorry, I couldn't prepare an answer. Please try again."
    s.add("assistant", reply)
    T.run(s, "save_conversation", {})
    return {
        "session_id": s.id,
        "replies": [{"agent": "primary", "text": reply}],
        "current_agent": "primary",
        "intents": analysis["intents"],
        "underlying": analysis["underlying"],
        "trees": analysis["trees"],
        "tools_used": used_tools + [c["tool"] for c in s.tool_calls[before:] if c["tool"] not in used_tools],
        "escalation": None,
        "decision_path": ["Tara single-assistant LLM mode", "backend tools executed by FastAPI"],
        "profile": s.profile.known(),
        "transfer": None,
        "specialist_case": s.specialist_case,
    }
