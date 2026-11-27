from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db

router = APIRouter(tags=["Health"])


def _check_health(db: Session) -> dict:
    settings = get_settings()
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    db_kind = "postgresql" if "postgresql" in settings.DATABASE_URL else "sqlite"
    return {
        "status": "healthy" if db_ok else "degraded",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "database": {"connected": db_ok, "dialect": db_kind},
        "disclaimer": (
            "AUREQIS is an academic research prototype developed at VIT Pune in collaboration "
            "with Chatake Innoworks Pvt. Ltd. (CodeSmith Division). Not investment advice."
        ),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health")
def health_root(db: Session = Depends(get_db)):
    return _check_health(db)


@router.get("/api/health")
def health_api(db: Session = Depends(get_db)):
    return _check_health(db)
