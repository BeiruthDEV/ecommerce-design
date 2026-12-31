from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.database import get_db
from app.notifications.models import Notification
from app.notifications.schemas import NotificationResponse

router = APIRouter(
    prefix="/notifications", tags=["notifications"], dependencies=[Depends(require_admin)]
)


@router.get("", response_model=list[NotificationResponse])
def list_notifications(db: Session = Depends(get_db)):
    return db.query(Notification).order_by(Notification.created_at.desc()).all()
