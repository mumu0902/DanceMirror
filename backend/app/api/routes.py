"""HTTP API for local dance agent."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.agent.core import run_agent
from app.core.config import settings
from app.services.pose import analyze_video_pose, summarize_motion

router = APIRouter()


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    context: dict[str, Any] | None = None


class AnalyzeRequest(BaseModel):
    video_name: str
    max_frames: int = 90


@router.get("/status")
def status() -> dict[str, Any]:
    return {
        "app_env": settings.app_env,
        "llm_enabled": settings.llm_enabled,
        "llm_model": settings.llm_model,
        "llm_base_url": settings.llm_base_url,
        "upload_dir": settings.upload_dir,
        "output_dir": settings.output_dir,
    }


@router.post("/chat")
async def chat(body: ChatRequest) -> dict[str, Any]:
    result = await run_agent(body.message, body.context)
    return result


@router.post("/upload")
async def upload(file: UploadFile = File(...)) -> dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="缺少文件名")
    dest_dir = Path(settings.upload_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(file.filename).name
    dest = dest_dir / safe_name
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    return {
        "ok": True,
        "filename": safe_name,
        "url": f"/uploads/{safe_name}",
        "path": str(dest).replace("\\", "/"),
    }


@router.post("/analyze")
def analyze(body: AnalyzeRequest) -> dict[str, Any]:
    video = Path(settings.upload_dir) / Path(body.video_name).name
    if not video.is_file():
        raise HTTPException(status_code=404, detail=f"视频不存在: {body.video_name}")
    try:
        pose = analyze_video_pose(str(video), max_frames=body.max_frames)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    out_path = Path(settings.output_dir) / f"{video.stem}_pose.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(pose, ensure_ascii=False), encoding="utf-8")
    return {
        "ok": True,
        "pose_json": f"/outputs/{out_path.name}",
        "summary": summarize_motion(pose),
        "engine": pose.get("engine"),
        "frame_count": pose.get("frame_count"),
    }


@router.get("/pose/{name}")
def get_pose(name: str) -> Any:
    path = Path(settings.output_dir) / Path(name).name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="姿态文件不存在")
    return json.loads(path.read_text(encoding="utf-8"))
