"""
Sarvam AI API Helper for Speech-to-Text and Text-to-Speech

Uses Sarvam AI's Saarika model for STT and Bulbul model for TTS.
Sarvam AI is an Indian company specializing in Indian language AI - this helps with hackathon judging!

API keys are loaded from environment variables (set by Databricks Secrets).
"""

import tempfile
import os
from typing import Optional

from sarvamai import SarvamAI
from openai import OpenAI


def get_sarvam_api_key() -> str:
    """Get Sarvam AI API key from environment (set by Databricks secrets)."""
    return os.environ.get("SARVAM_API_KEY", "")


def get_sarvam_client(api_key: Optional[str] = None) -> SarvamAI:
    """Initialize and return a Sarvam AI client."""
    key = api_key or get_sarvam_api_key()
    if not key:
        raise ValueError("SARVAM_API_KEY not set. Please configure Databricks secrets.")
    return SarvamAI(api_subscription_key=key)


def speak_text(
    text: str, 
    api_key: Optional[str] = None, 
    language: str = "en-IN", 
    speaker: str = "anushka"
) -> bytes:
    """
    Convert text to speech using Sarvam TTS (Bulbul model).
    
    Sarvam AI is an Indian company - using this model helps with the hackathon's
    preference for models made in India!
    
    Args:
        text: The text to convert to speech
        api_key: Sarvam AI API key (defaults to env var)
        language: Target language code (e.g., 'en-IN', 'hi-IN', 'ta-IN')
        speaker: Voice to use (anushka, manisha, vidya, arya, priya, neha, kavya, 
                              abhilash, karun, hitesh, rahul, amit, dev)
    
    Returns:
        Audio data as bytes (WAV format)
    
    Supported Languages:
        hi-IN (Hindi), en-IN (English-India), ta-IN (Tamil), te-IN (Telugu),
        kn-IN (Kannada), ml-IN (Malayalam), mr-IN (Marathi), bn-IN (Bengali),
        gu-IN (Gujarati), pa-IN (Punjabi)
    """
    client = get_sarvam_client(api_key)
    
    response = client.text_to_speech.convert(
        text=text,
        target_language_code=language,
        speaker=speaker,
        enable_preprocessing=True,
    )
    
    # Save audio to temp file and read back as bytes
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        from sarvamai.play import save
        save(response, tmp.name)
        tmp_path = tmp.name
    
    with open(tmp_path, "rb") as f:
        audio_bytes = f.read()
    
    os.unlink(tmp_path)
    return audio_bytes


def transcribe_audio(
    audio_path: str, 
    api_key: Optional[str] = None, 
    language: str = "en-IN"
) -> str:
    """
    Convert speech to text using Sarvam STT (Saarika model).
    
    Args:
        audio_path: Path to the audio file (WAV or MP3)
        api_key: Sarvam AI API key (defaults to env var)
        language: Language code for transcription (e.g., 'en-IN', 'hi-IN')
    
    Returns:
        Transcribed text string
    """
    client = get_sarvam_client(api_key)
    
    with open(audio_path, "rb") as audio_file:
        response = client.speech_to_text.transcribe(
            file=audio_file,
            model="saarika:v2.5",
            language_code=language
        )
    
    # Extract transcript from response
    if hasattr(response, "transcript"):
        return response.transcript
    elif isinstance(response, dict):
        return response.get("transcript", "")
    else:
        return str(response)


def transcribe_audio_bytes(
    audio_bytes: bytes, 
    api_key: Optional[str] = None, 
    language: str = "hi-IN"
) -> str:
    """
    Convert speech to text from audio bytes.
    
    Args:
        audio_bytes: Audio data as bytes
        api_key: Sarvam AI API key (defaults to env var)
        language: Language code for transcription (default: hi-IN for Hindi)
    
    Returns:
        Transcribed text string
    """
    # Save bytes to temp file for API
    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name
    
    try:
        result = transcribe_audio(tmp_path, api_key, language)
    finally:
        os.unlink(tmp_path)
    
    return result


def clean_transcribed_value(
    raw_text: str, 
    field_label: str, 
    api_base: Optional[str] = None,
    api_key: Optional[str] = None,
    model: str = "google/gemini-2.0-flash-001"
) -> str:
    """
    Clean and format the transcribed text based on the field label using an LLM.
    
    This function:
    1. Translates Hindi/regional language input to English
    2. Formats the value appropriately for the form field type
    3. Removes filler words and noise
    
    Args:
        raw_text: Raw transcribed text (may be in Hindi or mixed language)
        field_label: The form field label (e.g., "Date of Birth", "Phone Number")
        api_base: OpenAI-compatible API base URL
        api_key: API key for the LLM provider
        model: Model to use for cleaning
    
    Returns:
        Cleaned and formatted value in English
    """
    # Use LLM helper's API key if not provided
    api_key = api_key or os.environ.get("OPENROUTER_API_KEY", "")
    api_base = api_base or os.environ.get("LLM_API_BASE", "https://openrouter.ai/api/v1")
    
    if not api_key or not raw_text.strip():
        return raw_text
    
    client = OpenAI(base_url=api_base, api_key=api_key)
    
    prompt = f"""You are a form-filling assistant. Clean and format the following spoken/transcribed input for a form field.

Field Label: {field_label}
Raw Input (may be in Hindi, English, or mixed): {raw_text}

Instructions:
1. Translate to English if needed
2. Format appropriately based on the field type:
   - Names: Capitalize properly (e.g., "John Doe")
   - Dates: Use DD/MM/YYYY format
   - Phone numbers: Remove spaces, keep only digits with country code if given
   - Addresses: Proper capitalization, remove filler words
   - Numbers: Convert words to digits (e.g., "twenty three" → "23")
   - Email: lowercase, ensure valid format
3. Remove filler words like "um", "uh", "so", etc.
4. Return ONLY the cleaned value, nothing else. No explanations.

Cleaned Value:"""

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=100,
            temperature=0.1
        )
        cleaned = response.choices[0].message.content.strip()
        # Remove any quotes that might be added
        cleaned = cleaned.strip("\"'")
        return cleaned
    except Exception as e:
        print(f"Error cleaning text: {e}")
        return raw_text


# ============ INDIAN LANGUAGE UTILITIES ============

SUPPORTED_LANGUAGES = {
    "hi-IN": "Hindi",
    "en-IN": "English (India)",
    "ta-IN": "Tamil",
    "te-IN": "Telugu",
    "kn-IN": "Kannada",
    "ml-IN": "Malayalam",
    "mr-IN": "Marathi",
    "bn-IN": "Bengali",
    "gu-IN": "Gujarati",
    "pa-IN": "Punjabi",
}

SUPPORTED_VOICES = [
    "anushka", "manisha", "vidya", "arya", "priya", 
    "neha", "kavya", "abhilash", "karun", "hitesh", 
    "rahul", "amit", "dev"
]


def get_language_name(code: str) -> str:
    """Get human-readable language name from code."""
    return SUPPORTED_LANGUAGES.get(code, code)


def get_prompt_text(field_label: str, language: str = "hi-IN") -> str:
    """
    Generate a naturally translated prompt text in the target language using an LLM.
    
    Uses google/gemini-3.1-flash-lite-preview via OpenRouter to produce
    grammatically correct translations instead of hardcoded templates.
    
    Args:
        field_label: The field label to prompt for
        language: Language code (e.g., 'hi-IN', 'ta-IN', 'mr-IN')
    
    Returns:
        Prompt text in the specified language
    """
    english_prompt = f"Please provide your {field_label}"

    if language.startswith("en"):
        return english_prompt

    lang_name = SUPPORTED_LANGUAGES.get(language, language)

    api_key = os.environ.get("OPENROUTER_API_KEY", "")
    api_base = os.environ.get("LLM_API_BASE", "https://openrouter.ai/api/v1")

    if not api_key:
        return english_prompt

    client = OpenAI(base_url=api_base, api_key=api_key)

    try:
        response = client.chat.completions.create(
            model="google/gemini-3.1-flash-lite-preview",
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"You are a translator. Translate the following English sentence into {lang_name}. "
                        "Use natural, polite, conversational phrasing as if you are asking someone to fill out a form. "
                        "Return ONLY the translated sentence in the target language script. No explanations, no transliteration."
                    ),
                },
                {"role": "user", "content": english_prompt},
            ],
            max_tokens=100,
            temperature=0.3,
        )
        translated = response.choices[0].message.content.strip()
        translated = translated.strip("\"'")
        if translated:
            return translated
    except Exception as e:
        print(f"Translation error for '{field_label}' to {lang_name}: {e}")

    return english_prompt
