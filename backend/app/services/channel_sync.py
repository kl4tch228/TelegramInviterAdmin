from sqlalchemy.orm import Session
from datetime import datetime
from typing import Dict, List, Optional
from app import models
from app.utils.telegram_client import (
    create_client_from_session,
    get_channel_participants,
    close_client
)
from app.utils.logger import log_to_db
import asyncio
import traceback

async def sync_channel_users(account_id: int, channel_username: str, db: Session, channel_id: Optional[int] = None) -> Dict:
    """
    Синхронизирует пользователей канала с базой данных.
    
    Args:
        account_id: ID аккаунта для использования
        channel_username: username канала
        db: SQLAlchemy session
        
    Returns:
        dict: {
            "success": bool,
            "added": int,
            "unsubscribed": int,
            "errors": List[str]
        }
    """
    log_to_db(
        f"Начало синхронизации канала '{channel_username}' с аккаунтом ID={account_id}",
        "INFO",
        db
    )
    
    # Получаем аккаунт
    try:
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
                "unsubscribed": 0,
                "errors": [error_msg]
            }
        
        log_to_db(
            f"Аккаунт найден: ID={account.id}, телефон={account.phone_number}, "
            f"файл сессии={account.session_file_path}, прокси ID={account.proxy_id}",
            "INFO",
            db
        )
    except Exception as e:
        error_msg = f"Ошибка при получении аккаунта ID={account_id}: {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR", db)
        return {
            "success": False,
            "added": 0,
            "unsubscribed": 0,
            "errors": [error_msg]
        }
    
    # Создаем клиент
    client = None
    try:
        log_to_db(
            f"Создание клиента Telethon из файла: {account.session_file_path}, прокси ID={account.proxy_id}",
            "INFO",
            db
        )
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
                "unsubscribed": 0,
                "errors": [error_msg]
            }
        
        log_to_db("Клиент Telethon успешно создан и авторизован", "SUCCESS", db)
    except Exception as e:
        error_msg = f"Ошибка при создании клиента Telethon: {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR", db)
        return {
            "success": False,
            "added": 0,
            "unsubscribed": 0,
            "errors": [error_msg]
        }
    
    try:
        # Получаем участников канала
        log_to_db(
            f"Получение участников канала '{channel_username}'...",
            "INFO",
            db
        )
        participants = await get_channel_participants(client, channel_username)
        
        if not participants:
            error_msg = f"Не удалось получить участников канала '{channel_username}' или канал пуст"
            log_to_db(error_msg, "WARNING", db)
            return {
                "success": False,
                "added": 0,
                "unsubscribed": 0,
                "errors": [error_msg]
            }
        
        log_to_db(
            f"Получено участников канала: {len(participants)}",
            "INFO",
            db
        )
        
        # Получаем текущих пользователей из БД (фильтруем по channel_id, если указан)
        if channel_id is not None:
            existing_users = db.query(models.ChannelUser).filter(models.ChannelUser.channel_id == channel_id).all()
        else:
            existing_users = db.query(models.ChannelUser).all()
        existing_user_ids = {user.user_id for user in existing_users}
        log_to_db(
            f"Текущих пользователей в БД: {len(existing_user_ids)}",
            "INFO",
            db
        )
        
        # Получаем ID участников канала
        channel_user_ids = {p["id"] for p in participants}
        
        added_count = 0
        unsubscribed_count = 0
        errors = []
        now = datetime.utcnow()
        
        # Добавляем новых пользователей
        log_to_db("Начало добавления новых пользователей...", "INFO", db)
        for participant in participants:
            user_id = participant["id"]
            if user_id not in existing_user_ids:
                try:
                    new_user = models.ChannelUser(
                        user_id=user_id,
                        account_id=account_id,
                        channel_id=channel_id,
                        date_added=now,
                        last_checked=now
                    )
                    db.add(new_user)
                    added_count += 1
                except Exception as e:
                    error_msg = f"Ошибка при добавлении пользователя {user_id}: {str(e)}\n{traceback.format_exc()}"
                    errors.append(error_msg)
                    log_to_db(error_msg, "ERROR", db)
        
        if added_count > 0:
            log_to_db(f"Добавлено новых пользователей: {added_count}", "SUCCESS", db)
        
        # Помечаем отписанных пользователей (только для текущего канала, если указан channel_id)
        log_to_db("Проверка отписанных пользователей...", "INFO", db)
        users_to_check = existing_users if channel_id is not None else existing_users
        for existing_user in users_to_check:
            if existing_user.user_id not in channel_user_ids:
                # Пользователь отписался
                if not existing_user.date_unsubscribed:
                    existing_user.date_unsubscribed = now
                    unsubscribed_count += 1
                    log_to_db(
                        f"Пользователь ID={existing_user.user_id} отписался от канала",
                        "WARNING",
                        db
                    )
                existing_user.last_checked = now
            else:
                # Пользователь вернулся (если был отписан)
                if existing_user.date_unsubscribed:
                    existing_user.date_unsubscribed = None
                    log_to_db(
                        f"Пользователь ID={existing_user.user_id} вернулся в канал",
                        "INFO",
                        db
                    )
                existing_user.last_checked = now
        
        if unsubscribed_count > 0:
            log_to_db(f"Отписалось пользователей: {unsubscribed_count}", "WARNING", db)
        
        db.commit()
        log_to_db(
            f"Синхронизация завершена успешно. Добавлено: {added_count}, Отписалось: {unsubscribed_count}",
            "SUCCESS",
            db
        )
        
        return {
            "success": True,
            "added": added_count,
            "unsubscribed": unsubscribed_count,
            "errors": errors
        }
        
    except Exception as e:
        db.rollback()
        error_msg = f"Критическая ошибка синхронизации: {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR", db)
        return {
            "success": False,
            "added": 0,
            "unsubscribed": 0,
            "errors": [error_msg]
        }
    finally:
        if client:
            try:
                await close_client(client)
                log_to_db("Клиент Telethon закрыт", "INFO", db)
            except Exception as e:
                error_msg = f"Ошибка при закрытии клиента: {str(e)}"
                log_to_db(error_msg, "WARNING", db)

def sync_channel_users_sync(account_id: int, channel_username: str, db: Session, channel_id: Optional[int] = None) -> Dict:
    """
    Синхронная обертка для sync_channel_users.
    """
    return asyncio.run(sync_channel_users(account_id, channel_username, db, channel_id))
