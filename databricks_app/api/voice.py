"""Voice TTS/STT endpoints using Sarvam AI."""

from fastapi import APIRouter, UploadFile, File, Form
from fastapi.responses import Response
from pydantic import BaseModel

from utils.sarvam_helper import (
    speak_text,
    transcribe_audio_bytes,
    clean_transcribed_value,
    SUPPORTED_LANGUAGES,
    SUPPORTED_VOICES,
    get_prompt_text,
)

router = APIRouter(prefix="/api")


class TTSRequest(BaseModel):
    text: str
    language: str = "en-IN"
    speaker: str = "anushka"


class CleanValueRequest(BaseModel):
    raw_text: str
    field_label: str


@router.post("/tts")
async def text_to_speech(req: TTSRequest):
    """Convert text to speech using Sarvam TTS."""
    audio_bytes = speak_text(
        text=req.text,
        language=req.language,
        speaker=req.speaker,
    )
    return Response(content=audio_bytes, media_type="audio/wav")


@router.post("/stt")
async def speech_to_text(
    file: UploadFile = File(...),
    language: str = Form("en-IN"),
):
    """Transcribe audio using Sarvam STT."""
    audio_bytes = await file.read()
    transcript = transcribe_audio_bytes(audio_bytes, language=language)
    return {"transcript": transcript}


@router.post("/clean-value")
async def clean_value(req: CleanValueRequest):
    """Clean a transcribed value using LLM."""
    cleaned = clean_transcribed_value(
        raw_text=req.raw_text,
        field_label=req.field_label,
    )
    return {"cleaned": cleaned}


@router.get("/tts/prompt")
async def get_tts_prompt(field_label: str, language: str = "en-IN"):
    """Get localized prompt text for a field."""
    return {"prompt": get_prompt_text(field_label, language)}


@router.get("/voice/config")
async def voice_config():
    """Return supported languages and voices."""
    return {
        "languages": SUPPORTED_LANGUAGES,
        "voices": SUPPORTED_VOICES,
    }
