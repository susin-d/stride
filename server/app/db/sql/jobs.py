"""Job applications."""

from __future__ import annotations

from typing import Any

from app.db.sql.table import Table
from app.models import Job


def job_to_dict(j: Job) -> dict[str, Any]:
    """Serialize Job model as a dictionary."""
    return {
        "id": j.id,
        "company": j.company,
        "role": j.role,
        "status": j.status,
        "location": j.location,
        "work_type": j.work_type,
        "salary": j.salary,
        "applied_date": j.applied_date,
        "interview_date": j.interview_date,
        "deadline": j.deadline,
        "resume_id": j.resume_id,
        "job_url": j.job_url,
        "notes": j.notes,
        "deleted": j.deleted,
        "deleted_at": j.deleted_at.isoformat() if j.deleted_at else None,
        "created_at": j.created_at.isoformat() if j.created_at else "",
        "updated_at": j.updated_at.isoformat() if j.updated_at else "",
    }


JOBS = Table(
    Job,
    job_to_dict,
    writable=frozenset(
        {
            "company", "role", "status", "location", "work_type", "salary", "applied_date",
            "interview_date", "deadline", "resume_id", "job_url", "notes",
        }
    ),
)
