"""
Utils package for Databricks PDF Form Filler
"""

from .databricks_storage import (
    get_workspace_client,
    get_sql_connection,
    upload_pdf_to_volume,
    upload_bytes_to_volume,
    download_pdf_from_volume,
    list_volume_files,
    generate_submission_id,
    log_submission,
    log_form_fields,
    log_audit_event,
    get_submission_stats,
    get_language_breakdown,
    get_recent_submissions,
    get_submissions_by_day,
    get_current_user,
    CATALOG,
    SCHEMA,
    UPLOADS_VOLUME,
    FILLED_VOLUME,
)

from .llm_helper import detect_form_fields, encode_image
from .pdf_processor import pdf_to_images, overlay_text, draw_bounding_boxes
from .sarvam_helper import speak_text, transcribe_audio_bytes, clean_transcribed_value
