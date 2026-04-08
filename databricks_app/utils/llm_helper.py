"""
LLM Helper for PDF Form Field Detection

Uses OpenAI-compatible API (via OpenRouter) to detect form fields in PDF images.
API keys are loaded from environment variables (set by Databricks Secrets).
"""

import base64
import io
import json
import os
from typing import List, Dict, Any, Optional

from openai import OpenAI
from PIL import Image as PILImage

MAX_LLM_DIM = 1024


def get_api_key() -> str:
    """Get OpenRouter API key from environment (set by Databricks secrets)."""
    return os.environ.get("OPENROUTER_API_KEY", "")


def get_api_base() -> str:
    """Get API base URL. Defaults to OpenRouter."""
    return os.environ.get("LLM_API_BASE", "https://openrouter.ai/api/v1")


def get_model_name() -> str:
    """Get the model name to use for vision tasks."""
    return os.environ.get("LLM_MODEL_NAME", "google/gemini-3-flash-preview")


def encode_image(image_path: str) -> str:
    """Encode an image file to base64 string."""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("utf-8")


def encode_image_bytes(image_bytes: bytes) -> str:
    """Encode image bytes to base64 string."""
    return base64.b64encode(image_bytes).decode("utf-8")


def _resize_for_llm(image_path: str) -> tuple:
    """
    Resize image so the longest side is MAX_LLM_DIM pixels.
    Returns (base64_str, resized_width, resized_height).
    """
    img = PILImage.open(image_path)
    orig_w, orig_h = img.size

    scale = min(MAX_LLM_DIM / orig_w, MAX_LLM_DIM / orig_h)
    if scale < 1.0:
        new_w = int(orig_w * scale)
        new_h = int(orig_h * scale)
        img = img.resize((new_w, new_h), PILImage.LANCZOS)
    else:
        new_w, new_h = orig_w, orig_h

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    img.close()
    return b64, new_w, new_h


def detect_form_fields(
    image_path: str,
    api_base: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Sends the image to an OpenAI-compatible LLM (e.g., OpenRouter) to detect form fields.

    The image is resized to max 1024px before sending to the LLM to reduce
    cost and produce predictable pixel coordinates. The returned pixel coords
    are always normalised to our internal 0-1000 scale.

    Args:
        image_path: Path to the image file
        api_base: API base URL (defaults to env var or OpenRouter)
        api_key: API key (defaults to env var)
        model: Model name (defaults to env var)

    Returns:
        List of dicts: {'label': str, 'box_2d': [x1, y1, x2, y2], 'type': str}
        Coordinates are normalized 0-1000.
    """
    api_base = api_base or get_api_base()
    api_key = api_key or get_api_key()
    model = model or get_model_name()

    if image_path.startswith("file://"):
        image_path = image_path.replace("file://", "")

    base64_image, llm_w, llm_h = _resize_for_llm(image_path)

    if not api_key:
        print("Warning: No API Key provided. Set OPENROUTER_API_KEY environment variable.")
        return []

    client = OpenAI(base_url=api_base, api_key=api_key)

    prompt = (
        "Detect every blank input field in this form image.\n\n"
        "Input fields include:\n"
        "- Horizontal underlines / lines for handwriting\n"
        "- Empty rectangular boxes for typed data\n"
        "- Checkboxes or radio buttons\n\n"
        "Rules:\n"
        "1. Return bounding boxes as [xmin, ymin, xmax, ymax] on a 0–1000 "
        "normalised scale where (0,0) is top-left and (1000,1000) is "
        "bottom-right of the image.\n"
        "2. Box ONLY the writable/fillable blank area, NOT the label text. "
        "For 'Name: ________', box only the underline portion.\n"
        "3. Each box must be at least 25 units tall — pad thin underlines.\n"
        "4. Be visually precise: align boxes tightly to the actual input areas.\n\n"
        "Return ONLY valid JSON, no markdown fences or explanation:\n"
        "{\n"
        '  "form_fields": [\n'
        '    {"id": "field_001", "label_text": "Name", "type": "text_line", '
        '"bbox_2d": [xmin, ymin, xmax, ymax]}\n'
        "  ]\n"
        "}\n"
        'type: "text_box" | "text_line" | "checkbox"'
    )

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{base64_image}",
                            },
                        },
                    ],
                }
            ],
            max_tokens=1024,
        )

        content = response.choices[0].message.content
        print(f"LLM Response: {content}")

        content = content.replace("```json", "").replace("```", "").strip()
        return _parse_llm_response(content, llm_w, llm_h)

    except Exception as e:
        print(f"Exception calling LLM: {e}")
        return []


def _parse_llm_response(
    content: str,
    img_width: int,
    img_height: int,
) -> List[Dict[str, Any]]:
    """Parse the LLM response and extract form fields."""
    try:
        data = json.loads(content)
        raw_fields = data.get("form_fields", [])
        return _normalize_fields(raw_fields, img_width, img_height)
    except json.JSONDecodeError:
        print(f"Failed to parse JSON: {content}")
        try:
            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end > start:
                data = json.loads(content[start:end])
                raw_fields = data.get("form_fields", [])
                return _normalize_fields(raw_fields, img_width, img_height)
        except Exception:
            pass
        return []


def _normalize_fields(
    raw_fields: List[Dict],
    img_width: int,
    img_height: int,
) -> List[Dict[str, Any]]:
    """
    Ensure LLM output is on our internal 0-1000 scale.

    The prompt asks for 0-1000 normalised coords. Most models (Qwen, Gemini)
    comply and return values in that range. If a model returns pixel coords
    instead (detectable when any value clearly exceeds 1000), we rescale
    using the known image dimensions.

    Returns:
        List of {'label': str, 'box_2d': [x1, y1, x2, y2], 'type': str}
    """
    all_vals: List[float] = []
    for f in raw_fields:
        bbox = f.get("bbox_2d")
        if bbox and len(bbox) == 4:
            all_vals.extend(float(v) for v in bbox)

    max_val = max(all_vals) if all_vals else 0
    needs_rescale = max_val > 1050

    processed = []
    for f in raw_fields:
        bbox = f.get("bbox_2d")
        if not bbox or len(bbox) != 4:
            continue

        xmin, ymin, xmax, ymax = (float(v) for v in bbox)

        if needs_rescale:
            xmin = xmin * 1000 / img_width
            ymin = ymin * 1000 / img_height
            xmax = xmax * 1000 / img_width
            ymax = ymax * 1000 / img_height

        xmin = max(0, min(1000, int(xmin)))
        ymin = max(0, min(1000, int(ymin)))
        xmax = max(0, min(1000, int(xmax)))
        ymax = max(0, min(1000, int(ymax)))

        if ymax - ymin < 20:
            mid_y = (ymin + ymax) // 2
            ymin = max(0, mid_y - 10)
            ymax = min(1000, mid_y + 10)

        processed.append({
            "label": f.get("label_text") or f.get("id", "unknown"),
            "box_2d": [xmin, ymin, xmax, ymax],
            "type": f.get("type", "text_box"),
        })
    return processed


def generate_field_descriptions(
    image_path: str,
    fields: List[Dict[str, Any]],
    api_base: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Generate human-friendly descriptions for detected form fields.

    Takes the form image and the detected fields, then asks an LLM to produce
    a clear, actionable description for each blank — something a user would
    understand as a prompt for what to write.

    Args:
        image_path: Path to the page image
        fields: List of detected fields (each has label, box_2d, type)
        api_base: API base URL
        api_key: API key
        model: Model name

    Returns:
        The same list of fields, each augmented with a ``description`` key.
    """
    api_base = api_base or get_api_base()
    api_key = api_key or get_api_key()
    model = model or get_model_name()

    if not api_key or not fields:
        return fields

    base64_image, _, _ = _resize_for_llm(image_path)
    client = OpenAI(base_url=api_base, api_key=api_key)

    field_summary = json.dumps(
        [{"index": i, "label": f["label"], "type": f["type"]} for i, f in enumerate(fields)],
        indent=2,
    )

    prompt = (
        "You are looking at a scanned form. I have already detected the blank "
        "input fields listed below.  For each field, write a short, clear "
        "description (5-15 words) telling the user EXACTLY what to fill in.\n\n"
        "Detected fields:\n"
        f"{field_summary}\n\n"
        "Rules:\n"
        "1. Use the surrounding text, headings, and form context visible in "
        "the image to infer what each blank expects.\n"
        "2. Be specific: prefer 'Your 8-digit student entry number' over "
        "'Entry number'. Prefer 'Full name of the student' over 'Name'.\n"
        "3. If the field is part of a sentence, quote enough of the sentence "
        "so the user understands the context.\n"
        "4. Keep descriptions concise but unambiguous.\n"
        "5. Return ONLY valid JSON, no markdown fences:\n"
        '{"descriptions": ["description for field 0", "description for field 1", ...]}\n'
    )

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{base64_image}",
                            },
                        },
                    ],
                }
            ],
            max_tokens=1024,
        )

        content = response.choices[0].message.content
        print(f"Description LLM Response: {content}")
        content = content.replace("```json", "").replace("```", "").strip()

        data = json.loads(content)
        descriptions = data.get("descriptions", [])

        for i, f in enumerate(fields):
            if i < len(descriptions) and descriptions[i]:
                f["description"] = descriptions[i]
            else:
                f["description"] = f["label"]

    except Exception as e:
        print(f"Error generating field descriptions: {e}")
        for f in fields:
            f.setdefault("description", f["label"])

    return fields


def clean_form_value(
    raw_text: str,
    field_label: str,
    api_base: Optional[str] = None,
    api_key: Optional[str] = None,
    model: str = "google/gemini-2.0-flash-001"
) -> str:
    """
    Clean and format a transcribed/entered value using an LLM.
    Useful for formatting dates, phone numbers, names, etc.
    
    Args:
        raw_text: The raw input text
        field_label: The form field label for context
        api_base: API base URL
        api_key: API key
        model: Model to use (defaults to a fast model)
    
    Returns:
        Cleaned and formatted value
    """
    api_base = api_base or get_api_base()
    api_key = api_key or get_api_key()
    
    if not api_key or not raw_text.strip():
        return raw_text
    
    client = OpenAI(base_url=api_base, api_key=api_key)
    
    prompt = f"""You are a form-filling assistant. Clean and format the following input for a form field.

Field Label: {field_label}
Raw Input: {raw_text}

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
