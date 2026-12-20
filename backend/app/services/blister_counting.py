"""Image-based blister tablet counting through a configurable vision AI provider.

The model returns a proposal only. This module never writes inventory.
"""
from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.errors import ApiError

MAX_PROVIDER_RESPONSE_BYTES = 256 * 1024
SUPPORTED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def _invalid_response() -> ApiError:
    return ApiError(502, "Vision AI returned an invalid counting response", "vision_ai_invalid_response")


def _parse_result(payload: Any, model: str) -> dict:
    """Validate provider output strictly; never coerce strings into safety flags."""
    try:
        raw = payload["choices"][0]["message"]["content"]
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError("result must be an object")

        count = result.get("visible_tablet_count")
        if count is not None and (
            isinstance(count, bool)
            or not isinstance(count, (int, float))
            or not float(count).is_integer()
            or count < 0
            or count > 10000
        ):
            raise ValueError("invalid count")

        confidence_value = result.get("confidence", 0)
        if isinstance(confidence_value, bool) or not isinstance(confidence_value, (int, float)):
            raise ValueError("invalid confidence")
        confidence = float(confidence_value)
        if not 0 <= confidence <= 1:
            raise ValueError("confidence outside range")

        uncertain = result.get("uncertain", True)
        if not isinstance(uncertain, bool):
            raise ValueError("uncertain must be boolean")

        medicine_text = result.get("medicine_text")
        if medicine_text is not None and not isinstance(medicine_text, str):
            raise ValueError("medicine_text must be text")
        notes = result.get("notes", "")
        if notes is not None and not isinstance(notes, str):
            raise ValueError("notes must be text")

        return {
            "visible_tablet_count": int(count) if count is not None else None,
            "confidence": confidence,
            "medicine_text": medicine_text[:160] if medicine_text else None,
            "uncertain": uncertain,
            "notes": (notes or "")[:500],
            "provider_model": model,
            "requires_human_confirmation": True,
        }
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise _invalid_response() from exc


def count_blister_tablets(image_path: str, content_type: str) -> dict:
    settings = get_settings()
    if not settings.vision_ai_api_key:
        raise ApiError(503, "Vision AI is not configured. Set VISION_AI_API_KEY on the server.", "vision_ai_not_configured")
    if content_type not in SUPPORTED_IMAGE_TYPES:
        raise ApiError(415, "Unsupported captured image type", "unsupported_image_type")

    path = Path(image_path)
    if not path.is_file():
        raise ApiError(410, "The captured image is no longer available. Capture it again.", "capture_image_unavailable")

    try:
        image_bytes = path.read_bytes()
    except OSError as exc:
        raise ApiError(410, "The captured image is no longer available. Capture it again.", "capture_image_unavailable") from exc
    if not image_bytes:
        raise ApiError(410, "The captured image is empty. Capture it again.", "capture_image_unavailable")

    encoded = base64.b64encode(image_bytes).decode("ascii")
    prompt = (
        "Analyze a photograph of a tray containing multiple cut or opened blister pieces belonging "
        "to ONE already-selected medicine. Count every individual tablet/capsule visibly present across "
        "ALL blister pieces in the tray as one combined total. Do not count empty pockets, printed graphics, "
        "or infer hidden/covered tablets. Do not count the same tablet twice. If pieces overlap each other, "
        "tablets are covered, or glare, blur, foil or occlusion prevents a reliable count, lower confidence "
        "and explain that the pieces should be spread apart and photographed again. The operator has already "
        "selected and locked the medicine in the counting session; do not guess medicine identity from appearance. "
        "Identify visible medicine name/strength only if legible. "
        "Return ONLY JSON with keys: visible_tablet_count (integer or null), confidence (number 0..1), "
        "medicine_text (string or null), uncertain (boolean), notes (short string). "
        "A count is a visual estimate, not a stock transaction."
    )
    body = {
        "model": settings.vision_ai_model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "You are a cautious pharmacy blister-image counting assistant. Never guess obscured tablets."},
            {"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:{content_type};base64,{encoded}"}},
            ]},
        ],
    }
    request = urllib.request.Request(
        settings.vision_ai_base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.vision_ai_api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.vision_ai_timeout_seconds) as response:
            raw_payload = response.read(MAX_PROVIDER_RESPONSE_BYTES + 1)
        if len(raw_payload) > MAX_PROVIDER_RESPONSE_BYTES:
            raise _invalid_response()
        payload = json.loads(raw_payload.decode("utf-8"))
        return _parse_result(payload, settings.vision_ai_model)
    except urllib.error.HTTPError as exc:
        raise ApiError(502, f"Vision AI provider returned HTTP {exc.code}", "vision_ai_provider_error") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ApiError(503, "Vision AI service is temporarily unavailable", "vision_ai_unavailable") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise _invalid_response() from exc
