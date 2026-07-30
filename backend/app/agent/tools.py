"""Agent tools: video pose analysis, photo profile, motion export."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.services.pose import analyze_video_pose, summarize_motion


def tool_specs() -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "analyze_dance_video",
                "description": "分析本地舞蹈视频，提取姿态关键点与动作摘要。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "video_path": {
                            "type": "string",
                            "description": "视频文件相对路径或文件名",
                        },
                        "max_frames": {
                            "type": "integer",
                            "description": "最多分析帧数，默认 90",
                            "default": 90,
                        },
                    },
                    "required": ["video_path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "register_avatar_photo",
                "description": "登记用于生成 3D 小人的照片路径（一期先登记，后续接重建）。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "photo_path": {
                            "type": "string",
                            "description": "照片文件相对路径或文件名",
                        },
                        "display_name": {
                            "type": "string",
                            "description": "角色显示名",
                            "default": "me",
                        },
                    },
                    "required": ["photo_path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "list_workspace_files",
                "description": "列出 uploads / outputs 目录中的文件，便于确认已上传资源。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "kind": {
                            "type": "string",
                            "enum": ["uploads", "outputs", "all"],
                            "default": "all",
                        }
                    },
                },
            },
        },
    ]


def _resolve_upload(name: str) -> Path:
    path = Path(name)
    if path.is_file():
        return path
    candidate = Path(settings.upload_dir) / name
    if candidate.is_file():
        return candidate
    raise FileNotFoundError(f"找不到文件: {name}")


def run_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "analyze_dance_video":
        video = _resolve_upload(arguments["video_path"])
        max_frames = int(arguments.get("max_frames") or 90)
        result = analyze_video_pose(str(video), max_frames=max_frames)
        out_path = Path(settings.output_dir) / f"{video.stem}_pose.json"
        out_path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
        summary = summarize_motion(result)
        return {
            "ok": True,
            "pose_json": str(out_path).replace("\\", "/"),
            "summary": summary,
            "frame_count": result.get("frame_count", 0),
            "fps": result.get("fps", 0),
            "landmarks_preview": (result.get("frames") or [])[:3],
        }

    if name == "register_avatar_photo":
        photo = _resolve_upload(arguments["photo_path"])
        profile = {
            "display_name": arguments.get("display_name") or "me",
            "photo_path": str(photo).replace("\\", "/"),
            "photo_url": f"/uploads/{photo.name}",
            "avatar_mode": "procedural_skeleton",  # 一期：程序化骨骼小人
            "note": "完整照片重建将在后续版本接入",
        }
        out_path = Path(settings.output_dir) / "avatar_profile.json"
        out_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "profile": profile, "profile_path": str(out_path).replace("\\", "/")}

    if name == "list_workspace_files":
        kind = arguments.get("kind") or "all"
        files: dict[str, list[str]] = {}
        if kind in ("uploads", "all"):
            up = Path(settings.upload_dir)
            files["uploads"] = [p.name for p in up.glob("*") if p.is_file()] if up.exists() else []
        if kind in ("outputs", "all"):
            out = Path(settings.output_dir)
            files["outputs"] = [p.name for p in out.glob("*") if p.is_file()] if out.exists() else []
        return {"ok": True, "files": files}

    return {"ok": False, "error": f"未知工具: {name}"}
