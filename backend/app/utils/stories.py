from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timezone
from typing import Dict, Optional
from telethon import TelegramClient
from telethon.errors import FloodWaitError
from telethon.tl.functions.stories import GetPeerStoriesRequest
from app import models
from app.utils.telegram_client import create_client_from_session, close_client
from app.utils.logger import log_to_db_with_task
import traceback
import asyncio


def format_account_info(account: Optional[models.Account]) -> str:
    """
    Форматирует информацию об аккаунте для логов.
    
    Args:
        account: объект Account или None
        
    Returns:
        строка вида "ID={id}, phone={phone_number}" или пустая строка
    """
    if not account:
        return ""
    
    parts = [f"ID={account.id}"]
    if account.phone_number:
        parts.append(f"phone={account.phone_number}")
    
    return ", ".join(parts)


async def check_subscriber_stories(
    client: TelegramClient,
    subscriber: models.PotentialSubscriber,
    task_id: Optional[int],
    db: Session,
    account: Optional[models.Account] = None
) -> Dict:
    """
    Проверяет наличие и количество активных stories у подписчика.
    
    Args:
        client: TelegramClient
        subscriber: PotentialSubscriber
        task_id: ID задачи для логирования
        db: SQLAlchemy session
        account: объект Account для логирования
        
    Returns:
        dict: {
            "success": bool,
            "has_stories": bool,
            "stories_count": int,
            "error": str | None
        }
    """
    user_identifier = f"@{subscriber.username}" if subscriber.username else (subscriber.phone or f"ID={subscriber.user_id}")
    account_info = format_account_info(account)
    
    try:
        # Получаем entity пользователя
        try:
            if subscriber.username:
                user_entity = await client.get_entity(subscriber.username)
            elif subscriber.phone:
                user_entity = await client.get_entity(subscriber.phone)
            else:
                # Пытаемся получить по user_id
                user_entity = await client.get_entity(subscriber.user_id)
        except Exception as e:
            error_msg = f"Не удалось найти пользователя: {str(e)}"
            log_text = f"❌ Не удалось проверить stories для {user_identifier}\n"
            if account_info:
                log_text += f"Аккаунт: {account_info}\n"
            log_text += f"Ошибка: {error_msg}"
            log_to_db_with_task(log_text, task_id, "WARNING", db, task_type="story_check")
            return {
                "success": False,
                "has_stories": False,
                "stories_count": 0,
                "error": error_msg
            }
        
        # Получаем stories пользователя
        try:
            # Используем GetPeerStoriesRequest для получения stories пользователя
            # user_entity уже содержит всю необходимую информацию
            # Получаем stories напрямую через entity
            stories_result = await client(GetPeerStoriesRequest(peer=user_entity))
            
            # Проверяем наличие активных stories
            active_stories_count = 0
            has_active_stories = False
            
            # PeerStories содержит поле 'stories', которое обычно является словарем
            # где ключи - это ID stories, а значения - объекты StoryItem
            stories_list = []
            if hasattr(stories_result, 'stories') and stories_result.stories:
                stories_data = stories_result.stories
                # Если это словарь, получаем значения (объекты StoryItem)
                if isinstance(stories_data, dict):
                    stories_list = list(stories_data.values())
                # Если это список
                elif isinstance(stories_data, (list, tuple)):
                    stories_list = list(stories_data)
                # Если это объект с методом __iter__, но не строка
                elif hasattr(stories_data, '__iter__') and not isinstance(stories_data, (str, bytes)):
                    try:
                        stories_list = list(stories_data)
                    except (TypeError, ValueError) as e:
                        # Если не удалось преобразовать, логируем и продолжаем
                        log_text = f"⚠️ Не удалось преобразовать stories в список для {user_identifier}\n"
                        if account_info:
                            log_text += f"Аккаунт: {account_info}\n"
                        log_text += f"Тип данных: {type(stories_data)}, Ошибка: {str(e)}"
                        log_to_db_with_task(log_text, task_id, "WARNING", db, task_type="story_check")
                        stories_list = []
            
            # Проверяем каждую story на активность (не истекла ли)
            now = datetime.now(timezone.utc)
            
            for story in stories_list:
                # Проверяем, активна ли story (expire_date в будущем)
                if hasattr(story, 'expire_date'):
                    expire_date = story.expire_date
                    if expire_date and expire_date > now:
                        active_stories_count += 1
                        has_active_stories = True
                else:
                    # Если нет expire_date, считаем story активной
                    active_stories_count += 1
                    has_active_stories = True
            
            log_text = f"✅ Проверка stories для {user_identifier}\n"
            if account_info:
                log_text += f"Аккаунт: {account_info}\n"
            log_text += f"Результат: {'Есть активные stories' if has_active_stories else 'Нет активных stories'}\n"
            log_text += f"Количество активных stories: {active_stories_count}"
            log_to_db_with_task(log_text, task_id, "SUCCESS" if has_active_stories else "INFO", db, task_type="story_check")
            
            return {
                "success": True,
                "has_stories": has_active_stories,
                "stories_count": active_stories_count,
                "error": None
            }
            
        except Exception as e:
            error_msg = f"Ошибка при получении stories: {str(e)}"
            log_text = f"❌ Не удалось получить stories для {user_identifier}\n"
            if account_info:
                log_text += f"Аккаунт: {account_info}\n"
            log_text += f"Ошибка: {error_msg}"
            log_to_db_with_task(log_text, task_id, "WARNING", db, task_type="story_check")
            return {
                "success": False,
                "has_stories": False,
                "stories_count": 0,
                "error": error_msg
            }
            
    except FloodWaitError as e:
        error_msg = f"FloodWait: нужно подождать {e.seconds} секунд"
        log_text = f"⏳ Не удалось проверить stories для {user_identifier}\n"
        if account_info:
            log_text += f"Аккаунт: {account_info}\n"
        log_text += f"Ошибка: {error_msg}"
        log_to_db_with_task(log_text, task_id, "WARNING", db, task_type="story_check")
        return {
            "success": False,
            "has_stories": False,
            "stories_count": 0,
            "error": error_msg
        }
    except Exception as e:
        error_msg = f"Критическая ошибка при проверке stories: {str(e)}"
        log_text = f"❌ Критическая ошибка при проверке stories для {user_identifier}\n"
        if account_info:
            log_text += f"Аккаунт: {account_info}\n"
        log_text += f"Ошибка: {error_msg}\n"
        log_text += f"Traceback: {traceback.format_exc()}"
        log_to_db_with_task(log_text, task_id, "ERROR", db, task_type="story_check")
        return {
            "success": False,
            "has_stories": False,
            "stories_count": 0,
            "error": error_msg
        }


def get_next_subscriber_for_story_check(
    task: models.StoryCheckTask,
    db: Session
) -> Optional[models.PotentialSubscriber]:
    """
    Выбирает следующего подписчика для проверки stories.
    Фильтрует тех, кого уже проверяли в этой задаче.
    
    Args:
        task: StoryCheckTask
        db: SQLAlchemy session
        
    Returns:
        PotentialSubscriber или None
    """
    # Получаем ID подписчиков, которых уже проверяли в этой задаче
    checked_subscriber_ids = db.query(models.StoryCheckAttempt.subscriber_id).filter(
        models.StoryCheckAttempt.task_id == task.id
    ).distinct().all()
    
    checked_ids = {row[0] for row in checked_subscriber_ids}
    
    # Получаем всех потенциальных подписчиков, исключая тех, кого уже проверяли
    query = db.query(models.PotentialSubscriber).filter(
        ~models.PotentialSubscriber.id.in_(checked_ids) if checked_ids else True
    )
    
    # Сортируем по дате добавления
    query = query.order_by(models.PotentialSubscriber.date_added.asc())
    
    subscriber = query.first()
    return subscriber


async def process_story_check_task(
    task: models.StoryCheckTask,
    db: Session
) -> Dict:
    """
    Обрабатывает одну задачу проверки stories.
    
    Args:
        task: StoryCheckTask
        db: SQLAlchemy session
        
    Returns:
        dict с результатами обработки
    """
    if task.status != "active":
        return {"success": False, "message": f"Задача не активна (статус: {task.status})"}
    
    if task.deleted:
        return {"success": False, "message": "Задача удалена"}
    
    log_to_db_with_task(
        f"Начало обработки задачи проверки stories ID={task.id}",
        task.id,
        "INFO",
        db,
        task_type="story_check"
    )
    
    # Получаем аккаунт
    account = db.query(models.Account).filter(
        models.Account.id == task.account_id,
        models.Account.deleted == False,
        models.Account.session_file_path.isnot(None)
    ).first()
    
    if not account:
        error_msg = f"Аккаунт ID={task.account_id} не найден или не имеет сессии"
        log_to_db_with_task(error_msg, task.id, "ERROR", db, task_type="story_check")
        return {"success": False, "message": error_msg}
    
    # Проверяем прокси, если он указан
    proxy = None
    if account.proxy_id:
        proxy = db.query(models.Proxy).filter(
            models.Proxy.id == account.proxy_id,
            models.Proxy.deleted == False
        ).first()
        
        if not proxy:
            account_info = format_account_info(account)
            error_msg = f"Аккаунт {account_info} имеет указанный proxy_id={account.proxy_id}, но прокси не найден или удален."
            log_to_db_with_task(error_msg, task.id, "ERROR", db, task_type="story_check")
            return {"success": False, "message": error_msg}
    
    # Создаем клиент
    client = None
    try:
        client = await create_client_from_session(
            account.session_file_path,
            proxy_id=account.proxy_id,
            db=db
        )
        
        if not client:
            account_info = format_account_info(account)
            error_msg = f"Не удалось создать клиент для аккаунта {account_info}"
            log_to_db_with_task(error_msg, task.id, "ERROR", db, task_type="story_check")
            return {"success": False, "message": error_msg}
        
        processed_count = 0
        total_stories_found = 0
        
        # Подсчитываем уже найденные stories
        existing_stories = db.query(func.sum(models.StoryCheckAttempt.stories_count)).filter(
            models.StoryCheckAttempt.task_id == task.id,
            models.StoryCheckAttempt.has_stories == True
        ).scalar() or 0
        
        total_stories_found = existing_stories
        
        # Проверяем, не достигнут ли лимит
        if total_stories_found >= task.max_stories_total:
            log_to_db_with_task(
                f"Достигнут лимит stories: {total_stories_found} >= {task.max_stories_total}. Задача завершена.",
                task.id,
                "INFO",
                db,
                task_type="story_check"
            )
            task.status = "completed"
            task.updated_at = datetime.now(timezone.utc)
            db.commit()
            return {
                "success": True,
                "message": f"Достигнут лимит stories. Найдено: {total_stories_found}",
                "processed_count": 0
            }
        
        # Обрабатываем подписчиков до достижения лимита
        while total_stories_found < task.max_stories_total:
            # Получаем следующего подписчика
            subscriber = get_next_subscriber_for_story_check(task, db)
            
            if not subscriber:
                log_to_db_with_task(
                    f"Нет доступных подписчиков для проверки в задаче ID={task.id}",
                    task.id,
                    "INFO",
                    db,
                    task_type="story_check"
                )
                task.status = "completed"
                task.updated_at = datetime.now(timezone.utc)
                db.commit()
                break
            
            # Проверяем stories подписчика
            result = await check_subscriber_stories(
                client,
                subscriber,
                task.id,
                db,
                account=account
            )
            
            # Сохраняем попытку
            checked_at_time = datetime.now(timezone.utc)
            attempt = models.StoryCheckAttempt(
                task_id=task.id,
                subscriber_id=subscriber.id,
                account_id=account.id,
                has_stories=result["has_stories"],
                stories_count=result["stories_count"],
                checked_at=checked_at_time
            )
            db.add(attempt)
            
            # Обновляем счетчик найденных stories
            if result["has_stories"]:
                total_stories_found += result["stories_count"]
            
            db.commit()
            processed_count += 1
            
            # Проверяем лимит после каждой проверки
            if total_stories_found >= task.max_stories_total:
                log_to_db_with_task(
                    f"Достигнут лимит stories: {total_stories_found} >= {task.max_stories_total}. Задача завершена.",
                    task.id,
                    "INFO",
                    db
                )
                task.status = "completed"
                task.updated_at = datetime.now(timezone.utc)
                db.commit()
                break
            
            # Небольшая пауза между проверками
            await asyncio.sleep(1)
        
        await close_client(client)
        
        return {
            "success": True,
            "message": f"Обработано подписчиков: {processed_count}, найдено stories: {total_stories_found}",
            "processed_count": processed_count,
            "total_stories_found": total_stories_found
        }
        
    except Exception as e:
        account_info = format_account_info(account)
        error_msg = f"Ошибка при обработке задачи проверки stories: {str(e)}\n{traceback.format_exc()}"
        log_to_db_with_task(error_msg, task.id, "ERROR", db, task_type="story_check")
        if client:
            await close_client(client)
        return {
            "success": False,
            "message": error_msg
        }
