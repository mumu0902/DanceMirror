"""Pose extraction from dance videos (MediaPipe with OpenCV fallback)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np


# MediaPipe Pose 33 landmarks — names kept for frontend bone mapping
LANDMARK_NAMES = [
    "nose",
    "left_eye_inner",
    "left_eye",
    "left_eye_outer",
    "right_eye_inner",
    "right_eye",
    "right_eye_outer",
    "left_ear",
    "right_ear",
    "mouth_left",
    "mouth_right",
    "left_shoulder",
    "right_shoulder",
    "left_elbow",
    "right_elbow",
    "left_wrist",
    "right_wrist",
    "left_pinky",
    "right_pinky",
    "left_index",
    "right_index",
    "left_thumb",
    "right_thumb",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle",
    "left_heel",
    "right_heel",
    "left_foot_index",
    "right_foot_index",
]


def _try_mediapipe_pose():
    try:
        import mediapipe as mp

        return mp.solutions.pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            enable_segmentation=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
    except Exception:
        return None


def _landmarks_from_mp(landmarks) -> list[dict[str, float]]:
    points: list[dict[str, float]] = []
    for i, lm in enumerate(landmarks.landmark):
        points.append(
            {
                "name": LANDMARK_NAMES[i] if i < len(LANDMARK_NAMES) else f"p{i}",
                "x": float(lm.x),
                "y": float(lm.y),
                "z": float(lm.z),
                "visibility": float(lm.visibility),
            }
        )
    return points


def _synthetic_wave_pose(t: float) -> list[dict[str, float]]:
    """无 MediaPipe 时生成可调试的摆动姿态，保证前端能联调。"""
    arm = 0.15 * np.sin(t * 2.2)
    leg = 0.08 * np.sin(t * 1.6)

    def p(name: str, x: float, y: float, z: float = 0.0) -> dict[str, float]:
        return {"name": name, "x": x, "y": y, "z": z, "visibility": 1.0}

    return [
        p("nose", 0.5, 0.18),
        p("left_shoulder", 0.42, 0.32),
        p("right_shoulder", 0.58, 0.32),
        p("left_elbow", 0.34, 0.42 + arm * 0.2),
        p("right_elbow", 0.66, 0.42 - arm * 0.2),
        p("left_wrist", 0.30, 0.52 + arm),
        p("right_wrist", 0.70, 0.52 - arm),
        p("left_hip", 0.45, 0.55),
        p("right_hip", 0.55, 0.55),
        p("left_knee", 0.44, 0.72 + leg),
        p("right_knee", 0.56, 0.72 - leg),
        p("left_ankle", 0.43, 0.90),
        p("right_ankle", 0.57, 0.90),
    ]


def analyze_video_pose(video_path: str, max_frames: int = 90, stride: int = 2) -> dict[str, Any]:
    path = Path(video_path)
    if not path.is_file():
        raise FileNotFoundError(f"视频不存在: {video_path}")

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"无法打开视频: {video_path}")

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    pose = _try_mediapipe_pose()
    frames: list[dict[str, Any]] = []
    idx = 0
    kept = 0
    engine = "mediapipe" if pose is not None else "synthetic"

    try:
        while kept < max_frames:
            ok, frame = cap.read()
            if not ok:
                break
            if idx % stride != 0:
                idx += 1
                continue

            t = idx / max(fps, 1.0)
            if pose is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = pose.process(rgb)
                if result.pose_landmarks:
                    landmarks = _landmarks_from_mp(result.pose_landmarks)
                else:
                    landmarks = []
            else:
                landmarks = _synthetic_wave_pose(t)

            frames.append({"frame_index": idx, "time": round(t, 4), "landmarks": landmarks})
            kept += 1
            idx += 1
    finally:
        cap.release()
        if pose is not None:
            pose.close()

    return {
        "video": path.name,
        "engine": engine,
        "fps": fps,
        "width": width,
        "height": height,
        "frame_count": len(frames),
        "stride": stride,
        "frames": frames,
    }


def summarize_motion(pose_data: dict[str, Any]) -> dict[str, Any]:
    frames = pose_data.get("frames") or []
    if not frames:
        return {"duration_sec": 0, "activity_level": "none", "detected_ratio": 0}

    duration = float(frames[-1].get("time") or 0)
    detected = sum(1 for f in frames if f.get("landmarks"))
    ratio = detected / len(frames)

    # 用左右手腕位移粗略估计活跃度
    motion = 0.0
    prev = None
    for f in frames:
        lm = {p["name"]: p for p in (f.get("landmarks") or [])}
        if "left_wrist" not in lm or "right_wrist" not in lm:
            continue
        cur = np.array(
            [
                lm["left_wrist"]["x"],
                lm["left_wrist"]["y"],
                lm["right_wrist"]["x"],
                lm["right_wrist"]["y"],
            ]
        )
        if prev is not None:
            motion += float(np.linalg.norm(cur - prev))
        prev = cur

    if motion > 8:
        level = "high"
    elif motion > 3:
        level = "medium"
    elif motion > 0.5:
        level = "low"
    else:
        level = "idle"

    return {
        "duration_sec": round(duration, 2),
        "activity_level": level,
        "motion_score": round(motion, 3),
        "detected_ratio": round(ratio, 3),
        "engine": pose_data.get("engine"),
    }
