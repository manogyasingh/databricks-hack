"""Analytics endpoints backed by Delta Lake queries."""

from fastapi import APIRouter, Request

from utils.databricks_storage import (
    get_submission_stats,
    get_language_breakdown,
    get_recent_submissions,
    get_submissions_by_day,
    get_current_user,
)

router = APIRouter(prefix="/api/analytics")


def _df_to_records(df):
    if df is None or df.empty:
        return []
    return df.to_dict(orient="records")


@router.get("/stats")
async def stats():
    """Aggregate submission statistics."""
    return {"data": _df_to_records(get_submission_stats())}


@router.get("/languages")
async def languages():
    """Submission counts grouped by language."""
    return {"data": _df_to_records(get_language_breakdown())}


@router.get("/daily")
async def daily():
    """Submission counts grouped by day."""
    return {"data": _df_to_records(get_submissions_by_day())}


@router.get("/recent")
async def recent(limit: int = 10):
    """Most recent form submissions."""
    return {"data": _df_to_records(get_recent_submissions(limit))}


@router.get("/user")
async def user_info(request: Request):
    """Current user extracted from proxy headers."""
    headers_dict = dict(request.headers)
    return get_current_user(headers_dict)
