"""PDF upload, analysis, and generation endpoints."""

import os
import json
import time
import base64
import io
import tempfile
from typing import Dict, List

from fastapi import APIRouter, UploadFile, File, Request
from fastapi.responses import Response
from pydantic import BaseModel

from utils.pdf_processor import pdf_to_images, overlay_text
from utils.llm_helper import detect_form_fields, generate_field_descriptions
from utils.databricks_storage import (
    upload_pdf_to_volume,
    upload_bytes_to_volume,
    generate_submission_id,
    log_submission,
    log_form_fields,
    log_audit_event,
    get_current_user,
)

router = APIRouter(prefix="/api")

_sessions: Dict[str, dict] = {}


class AnalyzeRequest(BaseModel):
    submission_id: str


class FieldInput(BaseModel):
    page: int
    label: str
    box_2d: List[int]
    value: str = ""
    type: str = "text_box"
    input_method: str = "text"


class GenerateRequest(BaseModel):
    submission_id: str
    fields: List[FieldInput]
    voice_mode: bool = False
    language: str = "en-IN"


@router.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    """Upload a PDF, store in session, return page images as base64."""
    submission_id = generate_submission_id()
    pdf_bytes = await file.read()

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(pdf_bytes)
        tmp_path = tmp.name

    volume_path = None
    try:
        pdf_file = io.BytesIO(pdf_bytes)
        pdf_file.name = file.filename or f"{submission_id}.pdf"
        pdf_file.read = pdf_file.read  # sync read
        volume_path = upload_pdf_to_volume(pdf_file, submission_id)
        log_audit_event(submission_id, "upload", json.dumps({"path": volume_path}))
    except Exception:
        pass

    images = pdf_to_images(tmp_path)
    pages = []
    for i, img in enumerate(images):
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        pages.append({
            "index": i,
            "image": base64.b64encode(buf.getvalue()).decode(),
        })

    _sessions[submission_id] = {
        "tmp_path": tmp_path,
        "volume_path": volume_path or tmp_path,
        "pages": pages,
        "fields": {},
        "start_time": time.time(),
    }

    return {
        "submission_id": submission_id,
        "page_count": len(images),
        "pages": pages,
    }


@router.post("/analyze")
async def analyze_pdf(req: AnalyzeRequest):
    """Run LLM field detection on all pages of an uploaded PDF."""
    session = _sessions.get(req.submission_id)
    if not session:
        return {"error": "Session not found. Please re-upload."}

    tmp_path = session["tmp_path"]
    images = pdf_to_images(tmp_path)
    all_fields = []

    for i, img in enumerate(images):
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as img_tmp:
            img.save(img_tmp.name)
            img_path = img_tmp.name

        fields = detect_form_fields(img_path)
        if fields:
            fields = generate_field_descriptions(img_path, fields)
        for f in fields:
            f["page"] = i
        all_fields.extend(fields)

        os.unlink(img_path)

    session["fields"] = {i: [f for f in all_fields if f["page"] == i] for i in range(len(images))}

    log_audit_event(
        req.submission_id,
        "analyze",
        json.dumps({"pages": len(images), "total_fields": len(all_fields)}),
    )

    return {"fields": all_fields}


@router.post("/generate")
async def generate_pdf(req: GenerateRequest, request: Request):
    """Generate a filled PDF and return it as a downloadable file."""
    session = _sessions.get(req.submission_id)
    if not session:
        return {"error": "Session not found. Please re-upload."}

    tmp_path = session["tmp_path"]
    output_path = tmp_path.replace(".pdf", "_filled.pdf")

    filled_fields = [f.model_dump() for f in req.fields]
    overlay_text(tmp_path, filled_fields, output_path)

    processing_time = time.time() - session.get("start_time", time.time())

    try:
        with open(output_path, "rb") as f:
            filled_bytes = f.read()
        filled_vol = upload_bytes_to_volume(
            filled_bytes, f"{req.submission_id}_filled.pdf", "filled"
        )
    except Exception:
        filled_vol = output_path
        filled_bytes = None

    if filled_bytes is None:
        with open(output_path, "rb") as f:
            filled_bytes = f.read()

    headers_dict = dict(request.headers)
    user_info = get_current_user(headers_dict)
    try:
        log_submission(
            submission_id=req.submission_id,
            user_id=user_info["user_id"],
            original_pdf_path=session.get("volume_path", ""),
            filled_pdf_path=filled_vol,
            num_pages=len(session.get("fields", {})),
            num_fields=len(req.fields),
            voice_mode_used=req.voice_mode,
            language_used=req.language,
            processing_time_seconds=processing_time,
        )
        log_form_fields(req.submission_id, filled_fields)
    except Exception:
        pass

    _sessions.pop(req.submission_id, None)

    return Response(
        content=filled_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=filled_form.pdf"},
    )
