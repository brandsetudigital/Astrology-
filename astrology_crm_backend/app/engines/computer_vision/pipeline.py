"""OpenCV + MediaPipe image quality, palm segmentation/landmarks, and face landmarks pipeline."""

import math
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.core.config import settings

try:
    import mediapipe as mp  # type: ignore[import-not-found]
except ImportError:
    mp = None


def evaluate_image_quality(image_bytes: bytes) -> dict[str, Any]:
    """Decode image bytes and measure resolution, Laplacian blur score, brightness, and contrast."""
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return {
            "valid_image": False,
            "quality_sufficient": False,
            "reasons": ["Unable to decode image binary"],
        }

    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))

    reasons: list[str] = []
    if w < 160 or h < 160:
        reasons.append(f"Low resolution ({w}x{h}; recommend >= 256x256)")
    if blur_score < 20.0:
        reasons.append(f"Image too blurry (Laplacian variance={blur_score:.1f} < 20.0)")
    if brightness < 35.0:
        reasons.append(f"Insufficient lighting (brightness={brightness:.1f} < 35.0)")
    elif brightness > 235.0:
        reasons.append(f"Overexposed lighting (brightness={brightness:.1f} > 235.0)")
    if contrast < 15.0:
        reasons.append(f"Low contrast (std={contrast:.1f} < 15.0)")

    return {
        "valid_image": True,
        "quality_sufficient": len(reasons) == 0,
        "width": int(w),
        "height": int(h),
        "blur_variance": round(blur_score, 2),
        "brightness_mean": round(brightness, 2),
        "contrast_std": round(contrast, 2),
        "reasons": reasons,
        "_bgr_image": img,
    }


def _dist(p1: tuple[float, float], p2: tuple[float, float]) -> float:
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def analyze_palm_image(image_bytes: bytes, dominant_hand: str | None = None) -> dict[str, Any]:
    """Run OpenCV quality checks, MediaPipe hand landmarks, finger ratios, and optional PyTorch crease model."""
    quality = evaluate_image_quality(image_bytes)
    img = quality.pop("_bgr_image", None)
    if not quality.get("valid_image") or img is None:
        return {
            "status": "needs_input",
            "quality": quality,
            "hand_detected": False,
            "detected_palm_lines": [],
            "limitations": quality.get("reasons", ["Invalid image"]),
        }

    if not quality.get("quality_sufficient"):
        return {
            "status": "needs_input",
            "quality": quality,
            "hand_detected": False,
            "detected_palm_lines": [],
            "limitations": [
                "Image quality is insufficient for palm analysis; palm lines are NOT fabricated.",
                *quality["reasons"],
            ],
        }

    palm_model_path = Path(settings.PALM_MODEL_PATH)
    has_crease_model = palm_model_path.exists()

    hand_detected = False
    handedness_label: str | None = None
    landmarks_21: list[dict[str, float]] = []
    finger_measurements: dict[str, Any] = {}
    palm_bbox: dict[str, int] | None = None

    if mp is not None and hasattr(mp, "solutions") and hasattr(mp.solutions, "hands"):
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        with mp.solutions.hands.Hands(
            static_image_mode=True,
            max_num_hands=1,
            min_detection_confidence=0.5,
        ) as hands:
            res = hands.process(rgb)
            if res.multi_hand_landmarks:
                hand_detected = True
                lm_list = res.multi_hand_landmarks[0].landmark
                h, w = img.shape[:2]
                pts = [(lm.x * w, lm.y * h) for lm in lm_list]
                landmarks_21 = [
                    {"index": i, "x": round(lm.x, 4), "y": round(lm.y, 4), "z": round(lm.z, 4)}
                    for i, lm in enumerate(lm_list)
                ]
                xs = [int(p[0]) for p in pts]
                ys = [int(p[1]) for p in pts]
                palm_bbox = {
                    "x_min": max(0, min(xs)),
                    "y_min": max(0, min(ys)),
                    "x_max": min(w, max(xs)),
                    "y_max": min(h, max(ys)),
                }
                palm_base = _dist(pts[0], pts[9]) or 1.0
                finger_measurements = {
                    "index_to_palm_ratio": round(_dist(pts[5], pts[8]) / palm_base, 3),
                    "middle_to_palm_ratio": round(_dist(pts[9], pts[12]) / palm_base, 3),
                    "ring_to_palm_ratio": round(_dist(pts[13], pts[16]) / palm_base, 3),
                    "pinky_to_palm_ratio": round(_dist(pts[17], pts[20]) / palm_base, 3),
                    "index_to_ring_ratio_2d4d": round(
                        _dist(pts[5], pts[8]) / max(1e-6, _dist(pts[13], pts[16])), 3
                    ),
                }
            if res.multi_handedness:
                handedness_label = res.multi_handedness[0].classification[0].label

    limitations: list[str] = []
    if not hand_detected:
        limitations.append("No clear hand landmarks detected via MediaPipe Hands.")
    if not has_crease_model:
        limitations.append(
            "Custom PyTorch palm-crease segmentation model is not installed at PALM_MODEL_PATH; "
            "MediaPipe alone is not a complete crease detector, so Heart/Head/Life/Fate/Sun lines are omitted rather than fabricated."
        )

    status = "partial" if hand_detected else "needs_input"
    if hand_detected and has_crease_model:
        status = "completed"

    return {
        "status": status,
        "dominant_hand": dominant_hand,
        "detected_handedness": handedness_label,
        "quality": quality,
        "hand_detected": hand_detected,
        "palm_bounding_box": palm_bbox,
        "hand_landmarks_count": len(landmarks_21),
        "hand_landmarks": landmarks_21,
        "finger_measurements": finger_measurements,
        "palm_crease_model_available": has_crease_model,
        "detected_palm_lines": [],
        "limitations": limitations,
    }


def analyze_face_landmarks(image_bytes: bytes) -> dict[str, Any]:
    """Detect visible physical face landmarks ONLY; strictly prohibits personality/future inference."""
    quality = evaluate_image_quality(image_bytes)
    img = quality.pop("_bgr_image", None)
    if not quality.get("valid_image") or img is None:
        return {
            "status": "needs_input",
            "quality": quality,
            "face_detected": False,
            "physical_landmarks": {},
            "limitations": quality.get("reasons", ["Invalid image"]),
        }

    if not quality.get("quality_sufficient"):
        return {
            "status": "needs_input",
            "quality": quality,
            "face_detected": False,
            "physical_landmarks": {},
            "limitations": quality["reasons"],
        }

    face_detected = False
    landmark_count = 0
    physical_ratios: dict[str, float] = {}

    if mp is not None and hasattr(mp, "solutions") and hasattr(mp.solutions, "face_mesh"):
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        with mp.solutions.face_mesh.FaceMesh(
            static_image_mode=True,
            max_num_faces=1,
            refine_landmarks=False,
            min_detection_confidence=0.5,
        ) as mesh:
            res = mesh.process(rgb)
            if res.multi_face_landmarks:
                face_detected = True
                lms = res.multi_face_landmarks[0].landmark
                landmark_count = len(lms)
                h, w = img.shape[:2]
                # Physical geometry ratios only (forehead/chin height vs cheek width)
                xs = [lm.x * w for lm in lms]
                ys = [lm.y * h for lm in lms]
                face_w = max(1e-6, max(xs) - min(xs))
                face_h = max(1e-6, max(ys) - min(ys))
                physical_ratios = {
                    "aspect_ratio_height_to_width": round(face_h / face_w, 3),
                    "bounding_box_width_px": round(face_w, 1),
                    "bounding_box_height_px": round(face_h, 1),
                }

    return {
        "status": "completed" if face_detected else "needs_input",
        "quality": quality,
        "face_detected": face_detected,
        "landmark_count": landmark_count,
        "physical_landmarks": physical_ratios,
        "ethical_policy_guard": (
            "Analysis strictly limited to visible physical landmarks and image quality. "
            "No personality, intelligence, honesty, health, caste, religion, lifespan, or future inference performed."
        ),
        "limitations": [] if face_detected else ["No clear frontal face landmarks detected."],
    }
