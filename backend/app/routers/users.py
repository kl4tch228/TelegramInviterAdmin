from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from typing import Optional
from app import database, models, schemas
from app.services.channel_sync import sync_channel_users_sync
from app.utils.potential_subscribers import normalize_chat_link
from pydantic import BaseModel

router = APIRouter()

class SyncRequest(BaseModel):
    account_id: int
    channel_id: Optional[int] = None

@router.get("/", response_model=list[schemas.ChannelUser])
def read_users(
    skip: int = 0,
    limit: int = 100,
    unsubscribed: Optional[bool] = None,
    channel_id: Optional[int] = None,
    db: Session = Depends(database.get_db)
):
    query = db.query(models.ChannelUser).options(joinedload(models.ChannelUser.channel))
    
    if unsubscribed is True:
        query = query.filter(models.ChannelUser.date_unsubscribed.isnot(None))
    elif unsubscribed is False:
        query = query.filter(models.ChannelUser.date_unsubscribed.is_(None))
    
    if channel_id is not None:
        query = query.filter(models.ChannelUser.channel_id == channel_id)
    
    users = query.order_by(models.ChannelUser.date_added.desc()).offset(skip).limit(limit).all()
    return users

@router.get("/stats")
def get_users_stats(
    channel_id: Optional[int] = None,
    db: Session = Depends(database.get_db)
):
    """
    Возвращает статистику по пользователям.
    """
    query = db.query(models.ChannelUser)
    
    if channel_id is not None:
        query = query.filter(models.ChannelUser.channel_id == channel_id)
    
    total = query.count()
    active = query.filter(models.ChannelUser.date_unsubscribed.is_(None)).count()
    unsubscribed = query.filter(models.ChannelUser.date_unsubscribed.isnot(None)).count()
    
    return {
        "total": total or 0,
        "active": active or 0,
        "unsubscribed": unsubscribed or 0
    }

@router.post("/sync")
def sync_users(sync_request: SyncRequest, db: Session = Depends(database.get_db)):
    """
    Запускает синхронизацию пользователей канала. Требуется channel_id.
    """
    if sync_request.channel_id is None:
        raise HTTPException(status_code=400, detail="channel_id обязателен")
    channel = db.query(models.Channel).filter(
        models.Channel.id == sync_request.channel_id,
        models.Channel.deleted == False
    ).first()
    if not channel:
        raise HTTPException(status_code=404, detail="Канал не найден")
    channel_username = normalize_chat_link(channel.link)
    if not channel_username:
        raise HTTPException(status_code=400, detail="Некорректная ссылка канала")
    result = sync_channel_users_sync(sync_request.account_id, channel_username, db, sync_request.channel_id)
    
    if not result["success"]:
        raise HTTPException(
            status_code=400,
            detail=f"Ошибка синхронизации: {', '.join(result['errors'])}"
        )
    
    return {
        "message": "Синхронизация завершена",
        "added": result["added"],
        "unsubscribed": result["unsubscribed"],
        "errors": result["errors"]
    }

@router.get("/{user_id}", response_model=schemas.ChannelUser)
def read_user(user_id: int, db: Session = Depends(database.get_db)):
    user = db.query(models.ChannelUser).filter(models.ChannelUser.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user
