from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database.session import get_db
from app.models.entities import AuditLog, User

router = APIRouter(prefix="/api/audit", tags=["Audit Logs"])


@router.get("/logs")
def get_audit_logs(
    action: Optional[str] = Query(default=None),
    resource_type: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action == action.strip())
    if resource_type:
        q = q.filter(AuditLog.resource_type == resource_type.strip())

    total = q.count()
    items = q.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).offset(skip).limit(limit).all()

    return {
        "total": total,
        "items": [
            {
                "id": item.id,
                "user_id": item.user_id,
                "action": item.action,
                "resource_type": item.resource_type,
                "resource_id": item.resource_id,
                "status": item.status,
                "details": item.details_json,
                "ip_address": item.ip_address,
                "created_at": item.created_at.isoformat(),
            }
            for item in items
        ],
    }
