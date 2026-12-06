"""Built-in REST implementations for optional standalone `ImageBackend` and `NarrationBackend`."""

import base64
import io
import os
from pathlib import Path
import wave

import httpx
from PIL import Image

from setpiece.schemas import SetpieceError


def _save_image_bytes(raw: bytes, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(io.BytesIO(raw)) as img:
        rgb = img.convert("RGB")
        suffix = output_path.suffix.lower()
        if suffix == ".webp":
            rgb.save(output_path, format="WEBP", quality=90)
        elif suffix in (".jpg", ".jpeg"):
            rgb.save(output_path, format="JPEG", quality=90)
        else:
            rgb.save(output_path, format="PNG")
    return output_path


class GeminiImageBackend:
    """Generates plates using Google Gemini image models via REST (`GOOGLE_API_KEY` or `GEMINI_API_KEY`)."""

    name = "gemini-image"

    def __init__(self, model: str = "gemini-3-pro-image") -> None:
        self.model = model

    async def generate(
        self,
        prompt: str,
        output_path: Path,
        width: int | None = None,
        height: int | None = None,
    ) -> Path:
        api_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise SetpieceError(
                code="image-backend-unconfigured",
                message="GeminiImageBackend requires GOOGLE_API_KEY or GEMINI_API_KEY.",
                remedy="Set GOOGLE_API_KEY or GEMINI_API_KEY, or supply the plate directly in assets.json.",
            )
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={api_key}"
        attempts = [
            prompt,
            f"Generate a clean visual image depicting the following scene or surface texture with no text: {prompt}",
        ]
        async with httpx.AsyncClient(timeout=120.0) as client:
            for attempt_prompt in attempts:
                payload = {
                    "contents": [{"parts": [{"text": attempt_prompt}]}],
                    "generationConfig": {"responseModalities": ["IMAGE"]},
                }
                resp = await client.post(url, json=payload)
                if resp.status_code != 200:
                    raise SetpieceError(
                        code="image-generation-failed",
                        message=f"Gemini image generation failed ({resp.status_code}): {resp.text[:300]}",
                        remedy="Retry with an adjusted prompt, switch ImageBackend, or supply the plate in assets.json.",
                    )
                data = resp.json()
                for candidate in data.get("candidates", []):
                    for part in candidate.get("content", {}).get("parts", []):
                        inline = part.get("inlineData") or part.get("inline_data")
                        if inline and inline.get("data"):
                            return _save_image_bytes(base64.b64decode(inline["data"]), output_path)
        raise SetpieceError(
            code="image-generation-empty",
            message="Gemini image generation returned no image bytes.",
            remedy="Adjust the plate prompt or supply the plate manually in assets.json.",
        )


class OpenAIImageBackend:
    """Generates plates using OpenAI image API (`OPENAI_API_KEY`, honoring `OPENAI_BASE_URL`)."""

    name = "openai-image"

    def __init__(self, model: str = "gpt-image-1") -> None:
        self.model = model

    async def generate(
        self,
        prompt: str,
        output_path: Path,
        width: int | None = None,
        height: int | None = None,
    ) -> Path:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise SetpieceError(
                code="image-backend-unconfigured",
                message="OpenAIImageBackend requires OPENAI_API_KEY.",
                remedy="Set OPENAI_API_KEY or supply the plate directly in assets.json.",
            )
        base_url = (os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        size = "1536x1024"
        if width and height and height > width:
            size = "1024x1536"
        elif width and height and width == height:
            size = "1024x1024"
        payload = {"model": self.model, "prompt": prompt, "size": size}
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{base_url}/images/generations",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
        if resp.status_code != 200:
            raise SetpieceError(
                code="image-generation-failed",
                message=f"OpenAI image generation failed ({resp.status_code}): {resp.text[:300]}",
                remedy="Check OPENAI_API_KEY/model access, or supply the plate in assets.json.",
            )
        item = (resp.json().get("data") or [{}])[0]
        if item.get("b64_json"):
            return _save_image_bytes(base64.b64decode(item["b64_json"]), output_path)
        raise SetpieceError(
            code="image-generation-empty",
            message="OpenAI image generation returned no b64_json payload.",
            remedy="Retry or supply the plate manually in assets.json.",
        )


class OpenAINarrationBackend:
    """Synthesizes Cinematic narration audio clips via OpenAI Audio Speech API."""

    name = "openai-tts"

    def __init__(self, model: str = "gpt-4o-mini-tts", default_voice: str = "alloy") -> None:
        self.model = model
        self.default_voice = default_voice

    async def synthesize(self, text: str, output_path: Path, voice: str | None = None) -> Path:
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise SetpieceError(
                code="narration-backend-unconfigured",
                message="OpenAINarrationBackend requires OPENAI_API_KEY.",
                remedy="Set OPENAI_API_KEY or supply narration audio files in assets.json.",
            )
        base_url = (os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        payload = {
            "model": self.model,
            "voice": voice or self.default_voice,
            "input": text,
            "response_format": "mp3",
        }
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                f"{base_url}/audio/speech",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
        if resp.status_code != 200:
            raise SetpieceError(
                code="narration-synthesis-failed",
                message=f"OpenAI TTS synthesis failed ({resp.status_code}): {resp.text[:300]}",
                remedy="Check OPENAI_API_KEY/TTS access, or supply narration audio in assets.json.",
            )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(resp.content)
        return output_path


class GeminiNarrationBackend:
    """Synthesizes Cinematic narration audio via Gemini TTS REST (`GOOGLE_API_KEY` or `GEMINI_API_KEY`)."""

    name = "gemini-tts"

    def __init__(self, model: str = "gemini-3.8-flash-tts") -> None:
        self.model = model

    async def synthesize(self, text: str, output_path: Path, voice: str | None = None) -> Path:
        api_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise SetpieceError(
                code="narration-backend-unconfigured",
                message="GeminiNarrationBackend requires GOOGLE_API_KEY or GEMINI_API_KEY.",
                remedy="Set GOOGLE_API_KEY or GEMINI_API_KEY, or supply narration audio in assets.json.",
            )
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": text}]}],
            "generationConfig": {"responseModalities": ["AUDIO"]},
        }
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(url, json=payload)
        if resp.status_code != 200:
            raise SetpieceError(
                code="narration-synthesis-failed",
                message=f"Gemini TTS synthesis failed ({resp.status_code}): {resp.text[:300]}",
                remedy="Check Gemini TTS model access, or supply narration audio in assets.json.",
            )
        data = resp.json()
        for candidate in data.get("candidates", []):
            for part in candidate.get("content", {}).get("parts", []):
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    raw_audio = base64.b64decode(inline["data"])
                    mime = str(inline.get("mimeType") or inline.get("mime_type") or "")
                    target = output_path.with_suffix(".wav") if "pcm" in mime.lower() else output_path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if "pcm" in mime.lower():
                        with wave.open(str(target), "wb") as wf:
                            wf.setnchannels(1)
                            wf.setsampwidth(2)
                            wf.setframerate(24000)
                            wf.writeframes(raw_audio)
                    else:
                        target.write_bytes(raw_audio)
                    return target
        raise SetpieceError(
            code="narration-synthesis-empty",
            message="Gemini TTS returned no audio bytes.",
            remedy="Retry or supply narration audio manually in assets.json.",
        )
