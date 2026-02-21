from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload, noload
from typing import Optional
from app import database, models, schemas

router = APIRouter()

@router.get("/", response_model=list[schemas.Channel])
def read_channels(
    skip: int = 0,
    limit: int = 100,
    deleted: Optional[bool] = False,
    db: Session = Depends(database.get_db)
):
    # Загружаем admin_account, но исключаем admin_channels чтобы избежать циклической ссылки
    query = db.query(models.Channel).options(
        joinedload(models.Channel.admin_account).noload(models.Account.owned_channels)
    )
    if deleted is not None:
        query = query.filter(models.Channel.deleted == deleted)
    channels = query.offset(skip).limit(limit).all()
    return channels

@router.get("/{channel_id}", response_model=schemas.Channel)
def read_channel(channel_id: int, db: Session = Depends(database.get_db)):
    # Загружаем admin_account, но исключаем admin_channels чтобы избежать циклической ссылки
    channel = db.query(models.Channel).options(
        joinedload(models.Channel.admin_account).noload(models.Account.owned_channels)
    ).filter(models.Channel.id == channel_id).first()
    if channel is None:
        raise HTTPException(status_code=404, detail="Channel not found")
    return channel

@router.post("/", response_model=schemas.Channel)
def create_channel(channel: schemas.ChannelCreate, db: Session = Depends(database.get_db)):
    # Нормализация ссылки на канал (убираем @, https://t.me/ и т.д.)
    link = channel.link.strip()
    if link.startswith("https://t.me/"):
        link = link.replace("https://t.me/", "")
    elif link.startswith("t.me/"):
        link = link.replace("t.me/", "")
    if link.startswith("@"):
        link = link[1:]
    link = link.strip()
    
    if not link:
        raise HTTPException(status_code=400, detail="Ссылка на канал не может быть пустой")
    
    # Валидация admin_account_id, если указан
    if channel.admin_account_id is not None:
        account = db.query(models.Account).filter(
            models.Account.id == channel.admin_account_id,
            models.Account.deleted == False
        ).first()
        if not account:
            raise HTTPException(status_code=400, detail="Аккаунт администратора не найден или удален")
    
    db_channel = models.Channel(link=link, admin_account_id=channel.admin_account_id)
    db.add(db_channel)
    db.commit()
    # Загружаем admin_account для ответа, но исключаем admin_channels чтобы избежать циклической ссылки
    db_channel = db.query(models.Channel).options(
        joinedload(models.Channel.admin_account).noload(models.Account.owned_channels)
    ).filter(models.Channel.id == db_channel.id).first()
    return db_channel

@router.put("/{channel_id}", response_model=schemas.Channel)
def update_channel(
    channel_id: int,
    channel_update: schemas.ChannelUpdate,
    db: Session = Depends(database.get_db)
):
    db_channel = db.query(models.Channel).filter(models.Channel.id == channel_id).first()
    if db_channel is None:
        raise HTTPException(status_code=404, detail="Channel not found")
    
    if channel_update.link is not None:
        # Нормализация ссылки
        link = channel_update.link.strip()
        if link.startswith("https://t.me/"):
            link = link.replace("https://t.me/", "")
        elif link.startswith("t.me/"):
            link = link.replace("t.me/", "")
        if link.startswith("@"):
            link = link[1:]
        link = link.strip()
        
        if not link:
            raise HTTPException(status_code=400, detail="Ссылка на канал не может быть пустой")
        db_channel.link = link
    
    if channel_update.admin_account_id is not None:
        if channel_update.admin_account_id == 0:  # 0 означает "убрать администратора"
            db_channel.admin_account_id = None
        else:
            # Валидация admin_account_id
            account = db.query(models.Account).filter(
                models.Account.id == channel_update.admin_account_id,
                models.Account.deleted == False
            ).first()
            if not account:
                raise HTTPException(status_code=400, detail="Аккаунт администратора не найден или удален")
            db_channel.admin_account_id = channel_update.admin_account_id
    
    if channel_update.deleted is not None:
        db_channel.deleted = channel_update.deleted
    
    db.commit()
    # Загружаем admin_account для ответа, но исключаем admin_channels чтобы избежать циклической ссылки
    if db_channel.admin_account_id:
        # Используем joinedload с noload для исключения admin_channels
        db_channel = db.query(models.Channel).options(
            joinedload(models.Channel.admin_account).noload(models.Account.owned_channels)
        ).filter(models.Channel.id == db_channel.id).first()
    return db_channel

@router.delete("/{channel_id}", response_model=schemas.Channel)
def delete_channel(channel_id: int, db: Session = Depends(database.get_db)):
    db_channel = db.query(models.Channel).filter(models.Channel.id == channel_id).first()
    if db_channel is None:
        raise HTTPException(status_code=404, detail="Channel not found")
    
    db_channel.deleted = True
    db.commit()
    # Загружаем admin_account для ответа, но исключаем admin_channels чтобы избежать циклической ссылки
    db_channel = db.query(models.Channel).options(
        joinedload(models.Channel.admin_account).noload(models.Account.owned_channels)
    ).filter(models.Channel.id == db_channel.id).first()
    return db_channel
