import re
from typing import Optional, Dict, List
from telethon import TelegramClient
from telethon.errors import FloodWaitError
from sqlalchemy.orm import Session
from datetime import datetime
import traceback
from app import models
from app.utils.logger import log_to_db
from app.utils.telegram_client import create_client_from_session, close_client, get_channel_participants

def normalize_chat_link(link: str) -> Optional[str]:
    """
    Нормализует ссылку на чат Telegram, извлекая username.
    Примеры:
    - https://t.me/chatname -> chatname
    - @chatname -> chatname
    - chatname -> chatname
    """
    if not link:
        return None
    
    # Удаляем префиксы URL
    link = re.sub(r"https?://t\.me/", "", link, flags=re.IGNORECASE)
    # Удаляем символ @
    link = link.lstrip('@')
    
    return link.strip()

async def get_chat_info(
    client: TelegramClient,
    chat_link: str,
    db: Optional[Session] = None
) -> Dict:
    """
    Получает информацию о чате (название, chat_id) по ссылке.
    
    Args:
        client: TelegramClient
        chat_link: ссылка на чат (нормализованная)
        db: опциональная SQLAlchemy сессия для логирования
        
    Returns:
        dict: {
            "title": str,
            "chat_id": int,
            "success": bool,
            "error": str | None
        }
    """
    try:
        log_to_db(f"Получение информации о чате '{chat_link}'...", "INFO", db)
        
        # Получаем сущность чата
        chat_entity = await client.get_entity(chat_link)
        
        title = getattr(chat_entity, 'title', None)
        chat_id = getattr(chat_entity, 'id', None)
        
        if not title:
            # Если нет title, пробуем получить username
            title = getattr(chat_entity, 'username', None)
            if title:
                title = f"@{title}"
        
        log_to_db(
            f"Информация о чате получена: title={title}, chat_id={chat_id}",
            "SUCCESS",
            db
        )
        
        return {
            "title": title or chat_link,
            "chat_id": chat_id,
            "success": True,
            "error": None
        }
        
    except Exception as e:
        error_msg = f"Ошибка при получении информации о чате '{chat_link}': {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR", db)
        return {
            "title": None,
            "chat_id": None,
            "success": False,
            "error": error_msg
        }

async def parse_chat_participants(
    account_id: int,
    source_chat_id: int,
    db: Session
) -> Dict:
    """
    Парсит участников чата и сохраняет их в БД.
    
    Args:
        account_id: ID аккаунта для парсинга
        source_chat_id: ID источника (SourceChat)
        db: SQLAlchemy session
        
    Returns:
        dict: {
            "success": bool,
            "added": int,
            "updated": int,
            "errors": List[str]
        }
    """
    try:
        # Получаем источник
        source_chat = db.query(models.SourceChat).filter(
            models.SourceChat.id == source_chat_id,
            models.SourceChat.deleted == False
        ).first()
        
        if not source_chat:
            error_msg = f"Источник с ID {source_chat_id} не найден"
            log_to_db(error_msg, "ERROR", db)
            return {
                "success": False,
                "added": 0,
                "updated": 0,
                "errors": [error_msg]
            }
        
        # Получаем аккаунт
        account = db.query(models.Account).filter(
            models.Account.id == account_id,
            models.Account.deleted == False,
            models.Account.session_file_path.isnot(None)
        ).first()
        
        if not account:
            error_msg = f"Аккаунт ID={account_id} не найден или не имеет файла сессии"
            log_to_db(error_msg, "ERROR", db)
            return {
                "success": False,
                "added": 0,
                "updated": 0,
                "errors": [error_msg]
            }
        
        log_to_db(
            f"Начало парсинга участников чата '{source_chat.title}' (ID={source_chat_id}) с аккаунтом ID={account_id}",
            "INFO",
            db
        )
        
        # Создаем клиент
        client = None
        try:
            client = await create_client_from_session(
                account.session_file_path,
                proxy_id=account.proxy_id,
                db=db
            )
            
            if not client:
                error_msg = f"Не удалось создать клиент Telethon из файла: {account.session_file_path}"
                log_to_db(error_msg, "ERROR", db)
                return {
                    "success": False,
                    "added": 0,
                    "updated": 0,
                    "errors": [error_msg]
                }
            
            # Получаем участников чата
            participants = await get_channel_participants(client, source_chat.link)
            
            if not participants:
                error_msg = f"Не удалось получить участников чата '{source_chat.link}' или чат пуст"
                log_to_db(error_msg, "WARNING", db)
                return {
                    "success": False,
                    "added": 0,
                    "updated": 0,
                    "errors": [error_msg]
                }
            
            log_to_db(
                f"Получено участников чата: {len(participants)}",
                "INFO",
                db
            )
            
            added_count = 0
            updated_count = 0
            errors = []
            now = datetime.utcnow()
            
            # Обрабатываем каждого участника
            for participant in participants:
                try:
                    user_id = participant["id"]
                    
                    # Ищем существующего подписчика
                    subscriber = db.query(models.PotentialSubscriber).filter(
                        models.PotentialSubscriber.user_id == user_id
                    ).first()
                    
                    if subscriber:
                        # Обновляем данные подписчика
                        updated = False
                        if participant.get("username") and subscriber.username != participant["username"]:
                            subscriber.username = participant["username"]
                            updated = True
                        if participant.get("first_name") and subscriber.first_name != participant["first_name"]:
                            subscriber.first_name = participant["first_name"]
                            updated = True
                        if participant.get("last_name") and subscriber.last_name != participant["last_name"]:
                            subscriber.last_name = participant["last_name"]
                            updated = True
                        if participant.get("phone") and subscriber.phone != participant["phone"]:
                            subscriber.phone = participant["phone"]
                            updated = True
                        
                        if updated:
                            subscriber.last_updated = now
                            updated_count += 1
                    else:
                        # Создаем нового подписчика
                        subscriber = models.PotentialSubscriber(
                            user_id=user_id,
                            username=participant.get("username"),
                            phone=participant.get("phone"),
                            first_name=participant.get("first_name"),
                            last_name=participant.get("last_name"),
                            date_added=now,
                            last_updated=now
                        )
                        db.add(subscriber)
                        db.flush()  # Получаем ID
                        added_count += 1
                    
                    # Проверяем связь с источником
                    existing_relation = db.query(models.PotentialSubscriberChat).filter(
                        models.PotentialSubscriberChat.subscriber_id == subscriber.id,
                        models.PotentialSubscriberChat.source_chat_id == source_chat_id
                    ).first()
                    
                    if not existing_relation:
                        # Создаем связь
                        relation = models.PotentialSubscriberChat(
                            subscriber_id=subscriber.id,
                            source_chat_id=source_chat_id,
                            date_added=now
                        )
                        db.add(relation)
                    
                except Exception as e:
                    error_msg = f"Ошибка при обработке участника {participant.get('id', 'unknown')}: {str(e)}\n{traceback.format_exc()}"
                    errors.append(error_msg)
                    log_to_db(error_msg, "ERROR", db)
            
            db.commit()
            
            log_to_db(
                f"Парсинг завершен. Добавлено: {added_count}, Обновлено: {updated_count}",
                "SUCCESS",
                db
            )
            
            return {
                "success": True,
                "added": added_count,
                "updated": updated_count,
                "errors": errors
            }
            
        except Exception as e:
            db.rollback()
            error_msg = f"Критическая ошибка парсинга: {str(e)}\n{traceback.format_exc()}"
            log_to_db(error_msg, "ERROR", db)
            return {
                "success": False,
                "added": 0,
                "updated": 0,
                "errors": [error_msg]
            }
        finally:
            if client:
                await close_client(client)
                
    except Exception as e:
        db.rollback()
        error_msg = f"Ошибка при парсинге участников: {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR", db)
        return {
            "success": False,
            "added": 0,
            "updated": 0,
            "errors": [error_msg]
        }
