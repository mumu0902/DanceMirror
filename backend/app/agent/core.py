"""Local dance agent: LLM tools when enabled, otherwise rule-based for offline debug."""

from __future__ import annotations

import json
import re
from typing import Any

from app.agent.tools import run_tool, tool_specs
from app.core.config import settings


SYSTEM_PROMPT = """你是本地舞蹈动作分析智能体。
你可以调用工具分析视频姿态、登记照片形象、列出工作区文件。
回答简洁，用中文。完成工具调用后，用自然语言总结结果，并提示前端可加载姿态 JSON 做 3D 回放。
"""


def _rule_based_plan(message: str, context: dict[str, Any] | None) -> list[dict[str, Any]]:
    """无 LLM 时的本地规则：根据用户话术选择工具。"""
    text = message.lower()
    ctx = context or {}
    calls: list[dict[str, Any]] = []

    video = ctx.get("video_name") or _extract_filename(message, (".mp4", ".mov", ".avi", ".mkv", ".webm"))
    photo = ctx.get("photo_name") or _extract_filename(message, (".jpg", ".jpeg", ".png", ".webp"))

    if any(k in message for k in ("文件", "列表", "有什么", "uploads", "列出")):
        calls.append({"name": "list_workspace_files", "arguments": {"kind": "all"}})

    if photo or any(k in message for k in ("照片", "形象", "小人", "avatar", "注册")):
        if photo:
            calls.append(
                {
                    "name": "register_avatar_photo",
                    "arguments": {"photo_path": photo, "display_name": ctx.get("display_name") or "me"},
                }
            )

    if video or any(k in message for k in ("分析", "舞蹈", "动作", "姿态", "视频", "pose")):
        if video:
            calls.append(
                {
                    "name": "analyze_dance_video",
                    "arguments": {"video_path": video, "max_frames": int(ctx.get("max_frames") or 90)},
                }
            )
        elif not calls:
            calls.append({"name": "list_workspace_files", "arguments": {"kind": "uploads"}})

    if not calls:
        calls.append({"name": "list_workspace_files", "arguments": {"kind": "all"}})

    return calls


def _extract_filename(text: str, exts: tuple[str, ...]) -> str | None:
    for ext in exts:
        m = re.search(rf"([\w\-./\\]+\.{ext.lstrip('.')})", text, flags=re.IGNORECASE)
        if m:
            return m.group(1).replace("\\", "/").split("/")[-1]
    return None


def _format_reply(message: str, tool_results: list[dict[str, Any]]) -> str:
    parts = ["已完成本地工具调用。"]
    for item in tool_results:
        name = item.get("name")
        result = item.get("result") or {}
        if name == "analyze_dance_video" and result.get("ok"):
            s = result.get("summary") or {}
            parts.append(
                f"视频分析完成：{result.get('frame_count', 0)} 帧，"
                f"约 {s.get('duration_sec', 0)} 秒；姿态文件：{result.get('pose_json')}。"
                f"动作活跃度：{s.get('activity_level', 'n/a')}。"
            )
        elif name == "register_avatar_photo" and result.get("ok"):
            profile = result.get("profile") or {}
            parts.append(
                f"已登记形象「{profile.get('display_name')}」，"
                f"照片：{profile.get('photo_url')}（当前为程序化骨骼小人模式）。"
            )
        elif name == "list_workspace_files" and result.get("ok"):
            files = result.get("files") or {}
            parts.append(f"工作区文件：{json.dumps(files, ensure_ascii=False)}")
        elif result.get("error"):
            parts.append(f"工具 {name} 失败：{result['error']}")
    if "分析" in message and not any(i.get("name") == "analyze_dance_video" for i in tool_results):
        parts.append("如需分析视频，请先上传，或在消息里带上文件名（如 dance.mp4）。")
    return "\n".join(parts)


async def _llm_chat(message: str, context: dict[str, Any] | None) -> dict[str, Any]:
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)
    user_content = message
    if context:
        user_content += f"\n\n[context]\n{json.dumps(context, ensure_ascii=False)}"

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]

    first = await client.chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        tools=tool_specs(),
        tool_choice="auto",
    )
    assistant = first.choices[0].message
    tool_results: list[dict[str, Any]] = []

    if assistant.tool_calls:
        messages.append(
            {
                "role": "assistant",
                "content": assistant.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in assistant.tool_calls
                ],
            }
        )
        for tc in assistant.tool_calls:
            args = json.loads(tc.function.arguments or "{}")
            result = run_tool(tc.function.name, args)
            tool_results.append({"name": tc.function.name, "arguments": args, "result": result})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

        second = await client.chat.completions.create(
            model=settings.llm_model,
            messages=messages,
        )
        reply = second.choices[0].message.content or _format_reply(message, tool_results)
    else:
        reply = assistant.content or "我可以帮你分析舞蹈视频或登记照片形象。"

    return {
        "mode": "llm",
        "reply": reply,
        "tool_results": tool_results,
    }


async def run_agent(message: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
    if settings.llm_enabled:
        try:
            return await _llm_chat(message, context)
        except Exception as exc:  # noqa: BLE001 — 本地调试时回退规则 Agent
            fallback = await run_agent_rules(message, context)
            fallback["llm_error"] = str(exc)
            fallback["mode"] = "rules_fallback"
            return fallback
    return await run_agent_rules(message, context)


async def run_agent_rules(message: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
    calls = _rule_based_plan(message, context)
    tool_results: list[dict[str, Any]] = []
    for call in calls:
        try:
            result = run_tool(call["name"], call.get("arguments") or {})
        except Exception as exc:  # noqa: BLE001
            result = {"ok": False, "error": str(exc)}
        tool_results.append({"name": call["name"], "arguments": call.get("arguments") or {}, "result": result})
    return {
        "mode": "rules",
        "reply": _format_reply(message, tool_results),
        "tool_results": tool_results,
    }
