from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload
from typing import Optional, List
from app import database, models, schemas
from app.utils.potential_subscribers import normalize_chat_link, get_chat_info, parse_chat_participants
from app.utils.telegram_client import create_client_from_session, close_client
import asyncio

router = APIRouter()

# Endpoints для источников (SourceChat)

@router.get("/sources", response_model=list[schemas.SourceChat])
def read_source_chats(
    skip: int = 0,
    limit: int = 100,
    deleted: Optional[bool] = False,
    db: Session = Depends(database.get_db)
):
    """Получает список источников для парсинга."""
    query = db.query(models.SourceChat).options(joinedload(models.SourceChat.account))
    if deleted is not None:
        query = query.filter(models.SourceChat.deleted == deleted)
    source_chats = query.order_by(models.SourceChat.date_added.desc()).offset(skip).limit(limit).all()
    return source_chats

@router.get("/sources/{source_id}", response_model=schemas.SourceChat)
def read_source_chat(source_id: int, db: Session = Depends(database.get_db)):
    """Получает источник по ID."""
    source_chat = db.query(models.SourceChat).options(joinedload(models.SourceChat.account)).filter(
        models.SourceChat.id == source_id
    ).first()
    if source_chat is None:
        raise HTTPException(status_code=404, detail="Source chat not found")
    return source_chat

@router.post("/sources", response_model=schemas.SourceChat)
async def create_source_chat(
    source_chat: schemas.SourceChatCreate,
    db: Session = Depends(database.get_db)
):
    """Создает новый источник для парсинга."""
    # Нормализация ссылки
    normalized_link = normalize_chat_link(source_chat.link)
    if not normalized_link:
        raise HTTPException(status_code=400, detail="Неверный формат ссылки на чат")
    
    # Проверка на дубликаты
    existing = db.query(models.SourceChat).filter(
        models.SourceChat.link == normalized_link,
        models.SourceChat.deleted == False
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Источник с такой ссылкой уже существует")
    
    # Проверка account_id, если указан
    account = None
    if source_chat.account_id:
        account = db.query(models.Account).filter(
            models.Account.id == source_chat.account_id,
            models.Account.deleted == False
        ).first()
        if not account:
            raise HTTPException(status_code=400, detail="Аккаунт не найден или удален")
    
    # Создаем источник
    db_source_chat = models.SourceChat(
        link=normalized_link,
        account_id=source_chat.account_id
    )
    db.add(db_source_chat)
    db.flush()  # Получаем ID
    
    # Пытаемся получить информацию о чате, если есть аккаунт с сессией
    if account and account.session_file_path:
        client = None
        try:
            client = await create_client_from_session(
                account.session_file_path,
                proxy_id=account.proxy_id,
                db=db
            )
            if client:
                chat_info = await get_chat_info(client, normalized_link, db)
                if chat_info["success"]:
                    db_source_chat.title = chat_info["title"]
                    db_source_chat.chat_id = chat_info["chat_id"]
        except Exception as e:
            # Если не удалось получить информацию, продолжаем без нее
            pass
        finally:
            if client:
                await close_client(client)
    
    db.commit()
    db.refresh(db_source_chat)
    
    # Загружаем аккаунт для ответа
    if db_source_chat.account_id:
        db.refresh(db_source_chat, ['account'])
    
    return db_source_chat

@router.put("/sources/{source_id}", response_model=schemas.SourceChat)
def update_source_chat(
    source_id: int,
    source_chat_update: schemas.SourceChatUpdate,
    db: Session = Depends(database.get_db)
):
    """Обновляет источник."""
    db_source_chat = db.query(models.SourceChat).filter(
        models.SourceChat.id == source_id
    ).first()
    
    if db_source_chat is None:
        raise HTTPException(status_code=404, detail="Source chat not found")
    
    if source_chat_update.link is not None:
        normalized_link = normalize_chat_link(source_chat_update.link)
        if not normalized_link:
            raise HTTPException(status_code=400, detail="Неверный формат ссылки на чат")
        db_source_chat.link = normalized_link
    
    if source_chat_update.title is not None:
        db_source_chat.title = source_chat_update.title
    
    if source_chat_update.account_id is not None:
        if source_chat_update.account_id == 0:
            db_source_chat.account_id = None
        else:
            account = db.query(models.Account).filter(
                models.Account.id == source_chat_update.account_id,
                models.Account.deleted == False
            ).first()
            if not account:
                raise HTTPException(status_code=400, detail="Аккаунт не найден или удален")
            db_source_chat.account_id = source_chat_update.account_id
    
    if source_chat_update.deleted is not None:
        db_source_chat.deleted = source_chat_update.deleted
    
    db.commit()
    db.refresh(db_source_chat)
    
    if db_source_chat.account_id:
        db.refresh(db_source_chat, ['account'])
    
    return db_source_chat

@router.delete("/sources/{source_id}", response_model=schemas.SourceChat)
def delete_source_chat(source_id: int, db: Session = Depends(database.get_db)):
    """Удаляет источник (soft delete)."""
    db_source_chat = db.query(models.SourceChat).filter(
        models.SourceChat.id == source_id
    ).first()
    
    if db_source_chat is None:
        raise HTTPException(status_code=404, detail="Source chat not found")
    
    db_source_chat.deleted = True
    db.commit()
    db.refresh(db_source_chat)
    return db_source_chat

# Endpoints для подписчиков

@router.get("/", response_model=list[schemas.PotentialSubscriber])
def read_potential_subscribers(
    skip: int = 0,
    limit: int = 100,
    source_chat_id: Optional[int] = None,
    db: Session = Depends(database.get_db)
):
    """Получает список потенциальных подписчиков."""
    query = db.query(models.PotentialSubscriber).options(
        joinedload(models.PotentialSubscriber.source_chats)
    )
    
    # Фильтр по источнику, если указан
    if source_chat_id is not None:
        query = query.join(models.PotentialSubscriberChat).filter(
            models.PotentialSubscriberChat.source_chat_id == source_chat_id
        ).distinct()
    
    subscribers = query.order_by(models.PotentialSubscriber.date_added.desc()).offset(skip).limit(limit).all()
    return subscribers

@router.get("/count")
def get_potential_subscribers_count(
    source_chat_id: Optional[int] = None,
    db: Session = Depends(database.get_db)
):
    """Возвращает общее количество потенциальных подписчиков."""
    query = db.query(models.PotentialSubscriber)
    
    # Фильтр по источнику, если указан
    if source_chat_id is not None:
        query = query.join(models.PotentialSubscriberChat).filter(
            models.PotentialSubscriberChat.source_chat_id == source_chat_id
        ).distinct()
    
    count = query.count()
    return {"count": count}

@router.post("/parse")
async def parse_subscribers(
    parse_request: schemas.ParseRequest,
    db: Session = Depends(database.get_db)
):
    """Запускает парсинг участников выбранных источников."""
    # Проверяем аккаунт
    account = db.query(models.Account).filter(
        models.Account.id == parse_request.account_id,
        models.Account.deleted == False,
        models.Account.session_file_path.isnot(None)
    ).first()
    
    if not account:
        raise HTTPException(status_code=404, detail="Аккаунт не найден или не имеет файла сессии")
    
    # Проверяем источники
    source_chats = db.query(models.SourceChat).filter(
        models.SourceChat.id.in_(parse_request.source_chat_ids),
        models.SourceChat.deleted == False
    ).all()
    
    if len(source_chats) != len(parse_request.source_chat_ids):
        raise HTTPException(status_code=400, detail="Некоторые источники не найдены")
    
    total_added = 0
    total_updated = 0
    all_errors = []
    
    # Парсим каждый источник
    for source_chat in source_chats:
        result = await parse_chat_participants(
            parse_request.account_id,
            source_chat.id,
            db
        )
        
        total_added += result["added"]
        total_updated += result["updated"]
        all_errors.extend(result["errors"])
    
    return {
        "message": "Парсинг завершен",
        "total_added": total_added,
        "total_updated": total_updated,
        "errors": all_errors
    }
