"""
Databricks Storage Helper - Unity Catalog Volumes and Delta Lake Operations

This module provides functions for:
- Uploading/downloading PDFs to Unity Catalog Volumes
- Logging form submissions to Delta tables
- Reading analytics data from Delta tables
"""

import io
import os
import uuid
import base64
from datetime import datetime
from typing import List, Dict, Any, Optional

import pandas as pd
from databricks.sdk import WorkspaceClient
from databricks import sql
from databricks.sdk.core import Config

# Configuration
CATALOG = "workspace"
SCHEMA = "pdf_forms"
UPLOADS_VOLUME = f"/Volumes/{CATALOG}/{SCHEMA}/uploads"
FILLED_VOLUME = f"/Volumes/{CATALOG}/{SCHEMA}/filled"

# Delta table names
SUBMISSIONS_TABLE = f"{CATALOG}.{SCHEMA}.form_submissions"
FIELDS_TABLE = f"{CATALOG}.{SCHEMA}.form_fields"
AUDIT_TABLE = f"{CATALOG}.{SCHEMA}.audit_log"


def get_workspace_client() -> WorkspaceClient:
    """Get a cached WorkspaceClient instance."""
    return WorkspaceClient()


_sql_connection_cache: dict = {}

def get_sql_connection(http_path: str):
    """
    Get a cached SQL connection to Databricks.
    Uses environment variable for HTTP path if not provided.
    """
    if http_path in _sql_connection_cache:
        try:
            _sql_connection_cache[http_path].cursor().execute("SELECT 1")
            return _sql_connection_cache[http_path]
        except Exception:
            _sql_connection_cache.pop(http_path, None)

    cfg = Config()
    conn = sql.connect(
        server_hostname=cfg.host,
        http_path=http_path,
        credentials_provider=lambda: cfg.authenticate,
    )
    _sql_connection_cache[http_path] = conn
    return conn


def get_http_path() -> str:
    """Get SQL Warehouse HTTP path from environment."""
    # Try direct HTTP path first (manual config)
    http_path = os.environ.get("SQL_WAREHOUSE_HTTP_PATH", "")
    if http_path:
        return http_path
    # Fall back to warehouse ID from app resource (construct the path)
    warehouse_id = os.environ.get("SQL_WAREHOUSE_ID", "")
    if warehouse_id:
        return f"/sql/1.0/warehouses/{warehouse_id}"
    return ""


# ============ VOLUME OPERATIONS ============

def upload_pdf_to_volume(
    uploaded_file, 
    submission_id: str,
    volume_type: str = "uploads"
) -> str:
    """
    Upload a PDF file to Unity Catalog Volume.
    
    Args:
        uploaded_file: Streamlit UploadedFile object
        submission_id: Unique identifier for this submission
        volume_type: Either "uploads" or "filled"
    
    Returns:
        The full Volume path where the file was saved
    """
    w = get_workspace_client()
    
    # Determine volume path
    volume_base = UPLOADS_VOLUME if volume_type == "uploads" else FILLED_VOLUME
    file_name = f"{submission_id}.pdf"
    volume_path = f"{volume_base}/{file_name}"
    
    # Read file bytes and upload
    file_bytes = uploaded_file.read()
    binary_data = io.BytesIO(file_bytes)
    
    # Reset file position for re-reading if needed
    uploaded_file.seek(0)
    
    w.files.upload(volume_path, binary_data, overwrite=True)
    
    return volume_path


def upload_bytes_to_volume(
    file_bytes: bytes,
    file_name: str,
    volume_type: str = "filled"
) -> str:
    """
    Upload raw bytes to Unity Catalog Volume.
    
    Args:
        file_bytes: The raw file bytes
        file_name: Name for the file
        volume_type: Either "uploads" or "filled"
    
    Returns:
        The full Volume path where the file was saved
    """
    w = get_workspace_client()
    
    volume_base = UPLOADS_VOLUME if volume_type == "uploads" else FILLED_VOLUME
    volume_path = f"{volume_base}/{file_name}"
    
    binary_data = io.BytesIO(file_bytes)
    w.files.upload(volume_path, binary_data, overwrite=True)
    
    return volume_path


def download_pdf_from_volume(volume_path: str) -> bytes:
    """
    Download a PDF file from Unity Catalog Volume.
    
    Args:
        volume_path: Full path to the file in the Volume
    
    Returns:
        The file content as bytes
    """
    w = get_workspace_client()
    response = w.files.download(volume_path)
    return response.contents.read()


def list_volume_files(volume_type: str = "uploads") -> List[str]:
    """
    List all files in a Volume.
    
    Args:
        volume_type: Either "uploads" or "filled"
    
    Returns:
        List of file paths
    """
    w = get_workspace_client()
    volume_base = UPLOADS_VOLUME if volume_type == "uploads" else FILLED_VOLUME
    
    try:
        files = w.files.list_directory_contents(volume_base)
        return [f.path for f in files if f.path.endswith(".pdf")]
    except Exception as e:
        print(f"Error listing volume files: {e}")
        return []


# ============ DELTA LAKE OPERATIONS ============

def generate_submission_id() -> str:
    """Generate a unique submission ID."""
    return str(uuid.uuid4())[:8]


def log_submission(
    submission_id: str,
    user_id: str,
    original_pdf_path: str,
    filled_pdf_path: str,
    num_pages: int,
    num_fields: int,
    voice_mode_used: bool,
    language_used: str,
    processing_time_seconds: float
) -> bool:
    """
    Log a form submission to the Delta table.
    
    Returns:
        True if successful, False otherwise
    """
    http_path = get_http_path()
    if not http_path:
        print("Warning: SQL_WAREHOUSE_HTTP_PATH not set, skipping Delta logging")
        return False
    
    try:
        conn = get_sql_connection(http_path)
        with conn.cursor() as cursor:
            cursor.execute(f"""
                INSERT INTO {SUBMISSIONS_TABLE} 
                (submission_id, user_id, original_pdf_path, filled_pdf_path, 
                 num_pages, num_fields, voice_mode_used, language_used, 
                 created_at, processing_time_seconds)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                submission_id, user_id, original_pdf_path, filled_pdf_path,
                num_pages, num_fields, voice_mode_used, language_used,
                datetime.now(), processing_time_seconds
            ))
        return True
    except Exception as e:
        print(f"Error logging submission: {e}")
        return False


def log_form_fields(
    submission_id: str,
    fields: List[Dict[str, Any]]
) -> bool:
    """
    Log form fields to the Delta table.
    
    Args:
        submission_id: The submission these fields belong to
        fields: List of field dicts with label, value, box_2d, etc.
    
    Returns:
        True if successful, False otherwise
    """
    http_path = get_http_path()
    if not http_path:
        return False
    
    try:
        conn = get_sql_connection(http_path)
        with conn.cursor() as cursor:
            for i, field in enumerate(fields):
                field_id = f"{submission_id}_{i}"
                bbox = field.get("box_2d", [0, 0, 0, 0])
                
                cursor.execute(f"""
                    INSERT INTO {FIELDS_TABLE}
                    (field_id, submission_id, page_number, field_label, 
                     field_type, field_value, bbox_coordinates, input_method,
                     raw_transcription, cleaned_value)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    field_id,
                    submission_id,
                    field.get("page", 0),
                    field.get("label", f"Field {i+1}"),
                    field.get("type", "text_box"),
                    field.get("value", ""),
                    str(bbox),  # Store as string representation
                    field.get("input_method", "text"),
                    field.get("raw_transcription", ""),
                    field.get("cleaned_value", field.get("value", ""))
                ))
        return True
    except Exception as e:
        print(f"Error logging form fields: {e}")
        return False


def log_audit_event(
    submission_id: str,
    action: str,
    details: str
) -> bool:
    """
    Log an audit event to track user actions.
    
    Args:
        submission_id: The submission this event relates to (can be empty)
        action: Type of action (upload, analyze, fill_field, generate, etc.)
        details: JSON string with additional context
    
    Returns:
        True if successful, False otherwise
    """
    http_path = get_http_path()
    if not http_path:
        return False
    
    try:
        conn = get_sql_connection(http_path)
        with conn.cursor() as cursor:
            log_id = str(uuid.uuid4())[:12]
            cursor.execute(f"""
                INSERT INTO {AUDIT_TABLE}
                (log_id, submission_id, action, details, timestamp)
                VALUES (?, ?, ?, ?, ?)
            """, (log_id, submission_id, action, details, datetime.now()))
        return True
    except Exception as e:
        print(f"Error logging audit event: {e}")
        return False


# ============ ANALYTICS QUERIES ============

def get_submission_stats() -> Optional[pd.DataFrame]:
    """
    Get aggregate statistics about form submissions.
    
    Returns:
        DataFrame with stats or None if error
    """
    http_path = get_http_path()
    if not http_path:
        return None
    
    try:
        conn = get_sql_connection(http_path)
        with conn.cursor() as cursor:
            cursor.execute(f"""
                SELECT 
                    COUNT(*) as total_submissions,
                    SUM(CASE WHEN voice_mode_used THEN 1 ELSE 0 END) as voice_submissions,
                    SUM(CASE WHEN NOT voice_mode_used THEN 1 ELSE 0 END) as text_submissions,
                    AVG(processing_time_seconds) as avg_processing_time,
                    SUM(num_fields) as total_fields_filled,
                    COUNT(DISTINCT language_used) as languages_used
                FROM {SUBMISSIONS_TABLE}
            """)
            return cursor.fetchall_arrow().to_pandas()
    except Exception as e:
        print(f"Error fetching submission stats: {e}")
        return None


def get_language_breakdown() -> Optional[pd.DataFrame]:
    """
    Get breakdown of submissions by language.
    
    Returns:
        DataFrame with language counts or None if error
    """
    http_path = get_http_path()
    if not http_path:
        return None
    
    try:
        conn = get_sql_connection(http_path)
        with conn.cursor() as cursor:
            cursor.execute(f"""
                SELECT 
                    language_used,
                    COUNT(*) as count,
                    AVG(processing_time_seconds) as avg_time
                FROM {SUBMISSIONS_TABLE}
                GROUP BY language_used
                ORDER BY count DESC
            """)
            return cursor.fetchall_arrow().to_pandas()
    except Exception as e:
        print(f"Error fetching language breakdown: {e}")
        return None


def get_recent_submissions(limit: int = 10) -> Optional[pd.DataFrame]:
    """
    Get the most recent form submissions.
    
    Args:
        limit: Maximum number of submissions to return
    
    Returns:
        DataFrame with recent submissions or None if error
    """
    http_path = get_http_path()
    if not http_path:
        return None
    
    try:
        conn = get_sql_connection(http_path)
        with conn.cursor() as cursor:
            cursor.execute(f"""
                SELECT 
                    submission_id,
                    user_id,
                    num_pages,
                    num_fields,
                    voice_mode_used,
                    language_used,
                    created_at,
                    processing_time_seconds
                FROM {SUBMISSIONS_TABLE}
                ORDER BY created_at DESC
                LIMIT {limit}
            """)
            return cursor.fetchall_arrow().to_pandas()
    except Exception as e:
        print(f"Error fetching recent submissions: {e}")
        return None


def get_submissions_by_day() -> Optional[pd.DataFrame]:
    """
    Get submission counts grouped by day.
    
    Returns:
        DataFrame with daily submission counts or None if error
    """
    http_path = get_http_path()
    if not http_path:
        return None
    
    try:
        conn = get_sql_connection(http_path)
        with conn.cursor() as cursor:
            cursor.execute(f"""
                SELECT 
                    DATE(created_at) as date,
                    COUNT(*) as submissions,
                    SUM(num_fields) as fields_filled
                FROM {SUBMISSIONS_TABLE}
                GROUP BY DATE(created_at)
                ORDER BY date DESC
                LIMIT 30
            """)
            return cursor.fetchall_arrow().to_pandas()
    except Exception as e:
        print(f"Error fetching daily submissions: {e}")
        return None


# ============ USER INFO ============

def get_current_user(headers: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """
    Get information about the current user from HTTP headers.
    Works when running as a Databricks App.

    Args:
        headers: Dict of HTTP headers (from FastAPI Request). Falls back to defaults.
    
    Returns:
        Dict with user info (email, username, ip)
    """
    if headers:
        return {
            "email": headers.get("x-forwarded-email", "unknown"),
            "username": headers.get("x-forwarded-preferred-username", "unknown"),
            "user_id": headers.get("x-forwarded-user", "anonymous"),
            "ip": headers.get("x-real-ip", "unknown"),
        }
    return {
        "email": "local@dev.com",
        "username": "local_user",
        "user_id": "local",
        "ip": "127.0.0.1",
    }
