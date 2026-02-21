from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Tuple
from telethon import TelegramClient
from telethon.tl.functions.channels import InviteToChannelRequest
from telethon.errors import (
    UserAlreadyParticipantError,
    UserPrivacyRestrictedError,
    FloodWaitError,
    UsernameNotOccupiedError,
    PhoneNumberInvalidError
)
from app import models
from app.utils.telegram_client import create_client_from_session, close_client, make_account_admin_in_channel
from app.utils.logger import log_to_db_with_task
from app.utils.potential_subscribers import normalize_chat_link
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


async def invite_subscriber_by_username_or_phone(
    client: TelegramClient,
    channel_entity,
    subscriber: models.PotentialSubscriber,
    task_id: Optional[int],
    db: Session,
    account: Optional[models.Account] = None
) -> Dict:
    """
    Приглашает подписчика в канал по username или phone.
    Создает один подробный лог на попытку приглашения.
    
    Args:
        client: TelegramClient
        channel_entity: сущность канала
        subscriber: PotentialSubscriber
        db: SQLAlchemy session
        
    Returns:
        dict: {
            "success": bool,
            "status": str,  # success, failed, already_in_channel, no_username
            "error": str | None,
            "already_in_channel": bool
        }
    """
    user_identifier = f"@{subscriber.username}" if subscriber.username else (subscriber.phone or f"ID={subscriber.user_id}")
    log_details = []
    
    try:
        target_user = None
        found_by = None
        
        # Сначала пытаемся по username
        if subscriber.username:
            try:
                username = subscriber.username.lstrip('@')
                target_user = await client.get_entity(username)
                found_by = f"username @{username}"
                log_details.append(f"Найден по username @{username}")
            except UsernameNotOccupiedError:
                log_details.append(f"Username @{subscriber.username} не найден")
                target_user = None
            except Exception as e:
                log_details.append(f"Ошибка поиска по username: {str(e)}")
                target_user = None
        
        # Если не нашли по username, пробуем по phone
        if not target_user and subscriber.phone:
            try:
                # Нормализуем номер телефона (убираем +, пробелы и т.д.)
                phone = subscriber.phone.replace('+', '').replace(' ', '').replace('-', '')
                target_user = await client.get_entity(phone)
                found_by = f"телефону {subscriber.phone}"
                log_details.append(f"Найден по телефону {subscriber.phone}")
            except PhoneNumberInvalidError:
                log_details.append(f"Номер телефона {subscriber.phone} недействителен")
                target_user = None
            except Exception as e:
                log_details.append(f"Ошибка поиска по телефону: {str(e)}")
                target_user = None
        
        # Если не нашли ни по username, ни по phone
        if not target_user:
            error_msg = "Не удалось найти пользователя: нет username и phone или они недействительны"
            account_info = format_account_info(account)
            log_text = f"❌ Попытка пригласить {user_identifier} (ID: {subscriber.user_id})\n"
            if account_info:
                log_text += f"Аккаунт: {account_info}\n"
            log_text += "Детали поиска: " + "; ".join(log_details) + "\n"
            log_text += f"Результат: {error_msg}"
            log_to_db_with_task(log_text, task_id, "WARNING", db, task_type="inviting")
            return {
                "success": False,
                "status": "no_username",
                "error": error_msg,
                "already_in_channel": False
            }
        
        # Пытаемся пригласить
        try:
            await client(InviteToChannelRequest(
                channel=channel_entity,
                users=[target_user]
            ))
            
            # Проверяем, действительно ли пользователь был добавлен в канал
            # Это необходимо, так как при блокировке приглашений API может вернуть успех,
            # но пользователь фактически не будет добавлен
            try:
                # Небольшая задержка для обработки на стороне Telegram
                await asyncio.sleep(1)
                
                # Проверяем, является ли пользователь участником канала
                user_id = getattr(target_user, 'id', subscriber.user_id)
                
                # Используем iter_participants для эффективной проверки
                # Ограничиваем проверку первыми 1000 участниками для производительности
                user_found = False
                checked_count = 0
                max_check = 1000  # Ограничиваем проверку для больших каналов
                
                async for participant in client.iter_participants(channel_entity, limit=max_check):
                    if hasattr(participant, 'id') and participant.id == user_id:
                        user_found = True
                        break
                    checked_count += 1
                    if checked_count >= max_check:
                        # Если канал очень большой и мы проверили много участников,
                        # но не нашли пользователя, считаем что он не был добавлен
                        # (но это может быть ложно-отрицательный результат для очень больших каналов)
                        break
                
                if not user_found:
                    # Пользователь не был добавлен, вероятно из-за настроек приватности
                    error_msg = "Пользователь не был добавлен в канал из-за настроек приватности (блокировка приглашений)"
                    account_info = format_account_info(account)
                    log_text = f"❌ Не удалось пригласить {user_identifier} (ID: {subscriber.user_id})\n"
                    if account_info:
                        log_text += f"Аккаунт: {account_info}\n"
                    log_text += f"Найден по: {found_by}\n"
                    log_text += f"Ошибка: {error_msg}"
                    log_to_db_with_task(log_text, task_id, "WARNING", db, task_type="inviting")
                    return {
                        "success": False,
                        "status": "failed",
                        "error": error_msg,
                        "already_in_channel": False
                    }
            except Exception as check_error:
                # Если проверка не удалась, логируем, но считаем приглашение успешным
                # (чтобы не блокировать процесс из-за ошибок проверки)
                account_info = format_account_info(account)
                log_text = f"Не удалось проверить добавление пользователя {user_identifier} в канал: {str(check_error)}. Считаем приглашение успешным."
                if account_info:
                    log_text = f"Аккаунт: {account_info}\n{log_text}"
                log_to_db_with_task(
                    log_text,
                    task_id,
                    "WARNING",
                    db,
                    task_type="inviting"
                )
            
            # Успешное приглашение (пользователь действительно добавлен)
            account_info = format_account_info(account)
            log_text = f"✅ Успешно приглашен {user_identifier} (ID: {subscriber.user_id})\n"
            if account_info:
                log_text += f"Аккаунт: {account_info}\n"
            log_text += f"Найден по: {found_by}\n"
            log_text += "Результат: Пользователь добавлен в канал"
            log_to_db_with_task(log_text, task_id, "SUCCESS", db, task_type="inviting")
            
            return {
                "success": True,
                "status": "success",
                "error": None,
                "already_in_channel": False
            }
            
        except UserAlreadyParticipantError:
            account_info = format_account_info(account)
            log_text = f"ℹ️ {user_identifier} (ID: {subscriber.user_id}) уже в канале\n"
            if account_info:
                log_text += f"Аккаунт: {account_info}\n"
            log_text += f"Найден по: {found_by}\n"
            log_text += "Результат: Пользователь уже является участником"
            log_to_db_with_task(log_text, task_id, "INFO", db, task_type="inviting")
            return {
                "success": True,
                "status": "already_in_channel",
                "error": None,
                "already_in_channel": True
            }
        except UserPrivacyRestrictedError:
            error_msg = "У пользователя включены настройки приватности, которые запрещают добавление в группы/каналы"
            account_info = format_account_info(account)
            log_text = f"❌ Не удалось пригласить {user_identifier} (ID: {subscriber.user_id})\n"
            if account_info:
                log_text += f"Аккаунт: {account_info}\n"
            log_text += f"Найден по: {found_by}\n"
            log_text += f"Ошибка: {error_msg}"
            log_to_db_with_task(log_text, task_id, "WARNING", db, task_type="inviting")
            return {
                "success": False,
                "status": "failed",
                "error": error_msg,
                "already_in_channel": False
            }
        except FloodWaitError as e:
            error_msg = f"FloodWait: нужно подождать {e.seconds} секунд"
            account_info = format_account_info(account)
            log_text = f"⏳ Не удалось пригласить {user_identifier} (ID: {subscriber.user_id})\n"
            if account_info:
                log_text += f"Аккаунт: {account_info}\n"
            log_text += f"Найден по: {found_by}\n"
            log_text += f"Ошибка: {error_msg}"
            log_to_db_with_task(log_text, task_id, "WARNING", db, task_type="inviting")
            return {
                "success": False,
                "status": "failed",
                "error": error_msg,
                "already_in_channel": False
            }
        except Exception as e:
            error_msg = f"Ошибка при добавлении пользователя в канал: {str(e)}"
            account_info = format_account_info(account)
            log_text = f"❌ Не удалось пригласить {user_identifier} (ID: {subscriber.user_id})\n"
            if account_info:
                log_text += f"Аккаунт: {account_info}\n"
            log_text += f"Найден по: {found_by}\n"
            log_text += f"Ошибка: {error_msg}"
            # Для критических ошибок добавляем traceback
            if "traceback" in str(type(e)).lower() or len(str(e)) > 100:
                log_text += f"\nДетали: {traceback.format_exc()}"
            log_to_db_with_task(log_text, task_id, "ERROR", db, task_type="inviting")
            return {
                "success": False,
                "status": "failed",
                "error": error_msg,
                "already_in_channel": False
            }
            
    except Exception as e:
        error_msg = f"Критическая ошибка при приглашении подписчика: {str(e)}"
        account_info = format_account_info(account)
        log_text = f"❌ Критическая ошибка при попытке пригласить {user_identifier} (ID: {subscriber.user_id})\n"
        if account_info:
            log_text += f"Аккаунт: {account_info}\n"
        if log_details:
            log_text += "Детали поиска: " + "; ".join(log_details) + "\n"
        log_text += f"Ошибка: {error_msg}\n"
        log_text += f"Traceback: {traceback.format_exc()}"
        log_to_db_with_task(log_text, task_id, "ERROR", db, task_type="inviting")
        return {
            "success": False,
            "status": "failed",
            "error": error_msg,
            "already_in_channel": False
        }


def get_next_subscriber_for_task(
    task: models.InvitingTask,
    db: Session
) -> Optional[models.PotentialSubscriber]:
    """
    Выбирает следующего подписчика для приглашения.
    Фильтрует тех, кого уже пытались пригласить в этот канал (любая попытка, любой статус).
    Сортирует: сначала с username (приоритет), потом без, внутри каждой группы - случайно.
    
    Args:
        task: InvitingTask
        db: SQLAlchemy session
        
    Returns:
        PotentialSubscriber или None
    """
    # Получаем ID подписчиков, которых уже пытались пригласить в этот канал
    # Исключаем ВСЕ попытки навсегда (независимо от статуса и времени)
    invited_subscriber_ids = db.query(models.InvitationAttempt.subscriber_id).filter(
        models.InvitationAttempt.channel_id == task.channel_id
    ).distinct().all()
    
    invited_ids = {row[0] for row in invited_subscriber_ids}
    
    # Получаем всех потенциальных подписчиков, исключая тех, кого уже пытались пригласить
    query = db.query(models.PotentialSubscriber).filter(
        ~models.PotentialSubscriber.id.in_(invited_ids) if invited_ids else True
    )
    
    # Сортируем: сначала с username (приоритет), потом без, внутри каждой группы - случайно
    # Используем CASE для сортировки: username IS NOT NULL -> 0, username IS NULL -> 1
    from sqlalchemy import case
    query = query.order_by(
        case((models.PotentialSubscriber.username.isnot(None), 0), else_=1),
        func.random()
    )
    
    subscriber = query.first()
    return subscriber


def check_account_limit(
    task_account: models.InvitingTaskAccount,
    max_invites_per_day: int,
    db: Session
) -> Tuple[bool, int]:
    """
    Проверяет, не достигнут ли лимит для аккаунта (скользящие 24 часа).
    
    Args:
        task_account: InvitingTaskAccount
        max_invites_per_day: максимальное количество приглашений в день
        db: SQLAlchemy session
        
    Returns:
        (can_invite: bool, remaining: int)
    """
    now = datetime.now(timezone.utc)
    
    # Если еще не было приглашений
    if task_account.first_invite_time is None:
        return True, max_invites_per_day
    
    # Рассчитываем скользящие 24 часа
    # Убеждаемся, что first_invite_time имеет timezone
    first_invite = task_account.first_invite_time
    if first_invite.tzinfo is None:
        first_invite = first_invite.replace(tzinfo=timezone.utc)
    
    time_limit = first_invite + timedelta(hours=24)
    
    # Если прошло 24 часа, сбрасываем счетчик
    if now >= time_limit:
        task_account.invites_count = 0
        task_account.first_invite_time = None
        db.commit()
        return True, max_invites_per_day
    
    # Считаем успешные приглашения за последние 24 часа
    # (учитываем только success, не считаем already_in_channel, failed и т.д.)
    successful_count = db.query(func.count(models.InvitationAttempt.id)).filter(
        models.InvitationAttempt.task_id == task_account.task_id,
        models.InvitationAttempt.account_id == task_account.account_id,
        models.InvitationAttempt.status == "success",
        models.InvitationAttempt.attempted_at >= task_account.first_invite_time
    ).scalar()
    
    remaining = max(0, max_invites_per_day - successful_count)
    can_invite = successful_count < max_invites_per_day
    
    return can_invite, remaining


async def process_inviting_task(
    task: models.InvitingTask,
    db: Session
) -> Dict:
    """
    Обрабатывает одну задачу инвайтинга.
    
    Args:
        task: InvitingTask
        db: SQLAlchemy session
        
    Returns:
        dict с результатами обработки
    """
    if task.status != "active":
        return {"success": False, "message": f"Задача не активна (статус: {task.status})"}
    
    if task.deleted:
        return {"success": False, "message": "Задача удалена"}
    
    log_to_db_with_task(
        f"Начало обработки задачи инвайтинга ID={task.id} для канала ID={task.channel_id}",
        task.id,
        "INFO",
        db,
        task_type="inviting"
    )
    
    # Получаем сущность канала
    channel = db.query(models.Channel).filter(models.Channel.id == task.channel_id).first()
    if not channel:
        error_msg = f"Канал ID={task.channel_id} не найден"
        log_to_db_with_task(error_msg, task.id, "ERROR", db, task_type="inviting")
        return {"success": False, "message": error_msg}
    
    # Нормализуем ссылку на канал
    channel_link = normalize_chat_link(channel.link)
    
    # Получаем аккаунты задачи
    task_accounts = db.query(models.InvitingTaskAccount).filter(
        models.InvitingTaskAccount.task_id == task.id
    ).all()
    
    if not task_accounts:
        error_msg = "У задачи нет аккаунтов"
        log_to_db_with_task(error_msg, task.id, "WARNING", db, task_type="inviting")
        return {"success": False, "message": error_msg}
    
    # Перед проверкой лимитов проверяем и сбрасываем счетчики для аккаунтов, у которых прошло 24 часа
    # Это позволяет автоматически возобновлять задачи через 24 часа
    now = datetime.now(timezone.utc)
    for task_account in task_accounts:
        if task_account.first_invite_time:
            first_invite = task_account.first_invite_time
            if first_invite.tzinfo is None:
                first_invite = first_invite.replace(tzinfo=timezone.utc)
            time_limit = first_invite + timedelta(hours=24)
            # Если прошло 24 часа, сбрасываем счетчик
            if now >= time_limit:
                task_account.invites_count = 0
                task_account.first_invite_time = None
                # Получаем аккаунт для логирования
                temp_account = db.query(models.Account).filter(
                    models.Account.id == task_account.account_id
                ).first()
                account_info = format_account_info(temp_account) if temp_account else f"ID={task_account.account_id}"
                log_to_db_with_task(
                    f"Сброс лимита для аккаунта {account_info} (прошло 24 часа)",
                    task.id,
                    "INFO",
                    db,
                    task_type="inviting"
                )
    db.commit()
    
    all_accounts_limited = True
    processed_count = 0
    
    for task_account in task_accounts:
        # Проверяем лимит для аккаунта
        can_invite, remaining = check_account_limit(
            task_account,
            task.max_invites_per_day,
            db
        )
        
        if not can_invite:
            # Получаем аккаунт для логирования
            temp_account = db.query(models.Account).filter(
                models.Account.id == task_account.account_id
            ).first()
            account_info = format_account_info(temp_account) if temp_account else f"ID={task_account.account_id}"
            log_to_db_with_task(
                f"Аккаунт {account_info} достиг лимита приглашений",
                task.id,
                "INFO",
                db,
                task_type="inviting"
            )
            continue
        
        all_accounts_limited = False
        
        # Получаем аккаунт
        account = db.query(models.Account).filter(
            models.Account.id == task_account.account_id,
            models.Account.deleted == False,
            models.Account.session_file_path.isnot(None)
        ).first()
        
        if not account:
            account_info = f"ID={task_account.account_id}"
            log_to_db_with_task(
                f"Аккаунт {account_info} не найден или не имеет сессии",
                task.id,
                "WARNING",
                db,
                task_type="inviting"
            )
            continue
        
        # Проверяем прокси, если он указан
        if account.proxy_id:
            proxy = db.query(models.Proxy).filter(
                models.Proxy.id == account.proxy_id,
                models.Proxy.deleted == False
            ).first()
            
            if not proxy:
                account_info = format_account_info(account)
                log_to_db_with_task(
                    f"Аккаунт {account_info} имеет указанный proxy_id={account.proxy_id}, но прокси не найден или удален. Пропускаем аккаунт.",
                    task.id,
                    "ERROR",
                    db,
                    task_type="inviting"
                )
                continue
        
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
                log_to_db_with_task(
                    f"Не удалось создать клиент для аккаунта {account_info}",
                    task.id,
                    "ERROR",
                    db,
                    task_type="inviting"
                )
                continue
            
            # Получаем сущность канала через клиент
            try:
                channel_entity = await client.get_entity(channel_link)
            except Exception as e:
                account_info = format_account_info(account)
                log_to_db_with_task(
                    f"Не удалось получить сущность канала {channel_link} для аккаунта {account_info}: {str(e)}",
                    task.id,
                    "ERROR",
                    db,
                    task_type="inviting"
                )
                await close_client(client)
                continue
            
            # Получаем следующего подписчика
            subscriber = get_next_subscriber_for_task(task, db)
            
            if not subscriber:
                log_to_db_with_task(
                    f"Нет доступных подписчиков для приглашения в задаче ID={task.id}",
                    task.id,
                    "INFO",
                    db,
                    task_type="inviting"
                )
                await close_client(client)
                break  # Нет больше подписчиков, выходим из цикла
            
            # Приглашаем подписчика
            result = await invite_subscriber_by_username_or_phone(
                client,
                channel_entity,
                subscriber,
                task.id,
                db,
                account=account
            )
            
            # Проверяем ошибку "You can't write in this chat" - это означает, что аккаунт не является администратором
            if not result["success"] and result.get("error") and "can't write in this chat" in result["error"].lower():
                account_info = format_account_info(account)
                log_to_db_with_task(
                    f"Обнаружена ошибка прав доступа для аккаунта {account_info}. Попытка автоматического назначения администратором...",
                    task.id,
                    "WARNING",
                    db,
                    task_type="inviting"
                )
                
                # Пытаемся назначить аккаунт администратором
                # Нужно получить главного администратора канала
                if not channel.admin_account_id:
                    account_info = format_account_info(account)
                    error_msg = f"У канала нет главного администратора. Невозможно назначить аккаунт {account_info} администратором."
                    log_to_db_with_task(error_msg, task.id, "ERROR", db, task_type="inviting")
                    task.status = "stopped"
                    task.updated_at = datetime.now(timezone.utc)
                    db.commit()
                    return {
                        "success": False,
                        "message": "У аккаунта нет прав администратора, ошибка назначения права: " + error_msg,
                        "task_stopped": True
                    }
                
                # Получаем главного администратора
                owner_account = db.query(models.Account).filter(
                    models.Account.id == channel.admin_account_id,
                    models.Account.deleted == False,
                    models.Account.session_file_path.isnot(None)
                ).first()
                
                if not owner_account:
                    account_info = format_account_info(account)
                    error_msg = f"Главный администратор канала не найден или не имеет сессии. Аккаунт: {account_info}"
                    log_to_db_with_task(error_msg, task.id, "ERROR", db, task_type="inviting")
                    task.status = "stopped"
                    task.updated_at = datetime.now(timezone.utc)
                    db.commit()
                    return {
                        "success": False,
                        "message": "У аккаунта нет прав администратора, ошибка назначения права: " + error_msg,
                        "task_stopped": True
                    }
                
                # Создаем клиент главного администратора
                owner_client = None
                try:
                    owner_client = await create_client_from_session(
                        owner_account.session_file_path,
                        proxy_id=owner_account.proxy_id,
                        db=db
                    )
                    
                    if not owner_client:
                        account_info = format_account_info(account)
                        error_msg = f"Не удалось создать клиент для главного администратора. Аккаунт: {account_info}"
                        log_to_db_with_task(error_msg, task.id, "ERROR", db, task_type="inviting")
                        task.status = "stopped"
                        task.updated_at = datetime.now(timezone.utc)
                        db.commit()
                        return {
                            "success": False,
                            "message": "У аккаунта нет прав администратора, ошибка назначения права: " + error_msg,
                            "task_stopped": True
                        }
                    
                    # Получаем username канала (без @)
                    channel_username = channel_link.lstrip('@').lstrip('https://t.me/').lstrip('http://t.me/')
                    
                    # Пытаемся назначить аккаунт администратором
                    admin_result = await make_account_admin_in_channel(
                        owner_client,
                        channel_username,
                        account.phone_number or "",
                        account.username,
                        db=db
                    )
                    
                    await close_client(owner_client)
                    
                    if not admin_result["success"]:
                        error_msg = admin_result.get("error", "Неизвестная ошибка при назначении администратором")
                        account_info = format_account_info(account)
                        final_error_msg = f"У аккаунта {account_info} нет прав администратора, ошибка назначения права"
                        log_to_db_with_task(
                            f"Не удалось назначить аккаунт {account_info} администратором: {error_msg}",
                            task.id,
                            "ERROR",
                            db,
                            task_type="inviting"
                        )
                        task.status = "stopped"
                        task.updated_at = datetime.now(timezone.utc)
                        db.commit()
                        log_to_db_with_task(
                            final_error_msg,
                            task.id,
                            "ERROR",
                            db,
                            task_type="inviting"
                        )
                        return {
                            "success": False,
                            "message": final_error_msg,
                            "task_stopped": True
                        }
                    
                    # Успешно назначили администратором, сохраняем запись в channel_admins
                    try:
                        existing_admin = db.query(models.ChannelAdmin).filter(
                            models.ChannelAdmin.account_id == account.id,
                            models.ChannelAdmin.channel_id == task.channel_id
                        ).first()
                        
                        if not existing_admin:
                            channel_admin = models.ChannelAdmin(
                                account_id=account.id,
                                channel_id=task.channel_id,
                                deleted=False
                            )
                            db.add(channel_admin)
                        elif existing_admin.deleted:
                            existing_admin.deleted = False
                        db.commit()
                    except Exception as e:
                        account_info = format_account_info(account)
                        log_to_db_with_task(
                            f"Ошибка при сохранении записи channel_admins для аккаунта {account_info}: {str(e)}",
                            task.id,
                            "WARNING",
                            db,
                            task_type="inviting"
                        )
                    
                    account_info = format_account_info(account)
                    log_to_db_with_task(
                        f"Аккаунт {account_info} успешно назначен администратором. Повторная попытка приглашения...",
                        task.id,
                        "SUCCESS",
                        db,
                        task_type="inviting"
                    )
                    
                    # Повторяем попытку приглашения после назначения администратором
                    result = await invite_subscriber_by_username_or_phone(
                        client,
                        channel_entity,
                        subscriber,
                        task.id,
                        db,
                        account=account
                    )
                    
                except Exception as e:
                    error_msg = f"Ошибка при попытке назначить администратором: {str(e)}"
                    account_info = format_account_info(account)
                    final_error_msg = f"У аккаунта {account_info} нет прав администратора, ошибка назначения права"
                    log_to_db_with_task(f"Аккаунт {account_info}. {error_msg}", task.id, "ERROR", db, task_type="inviting")
                    if owner_client:
                        await close_client(owner_client)
                    task.status = "stopped"
                    task.updated_at = datetime.now(timezone.utc)
                    db.commit()
                    log_to_db_with_task(
                        final_error_msg,
                        task.id,
                        "ERROR",
                        db,
                        task_type="inviting"
                    )
                    return {
                        "success": False,
                        "message": final_error_msg,
                        "task_stopped": True
                    }
            
            # Сохраняем время попытки один раз для синхронизации
            attempted_at_time = datetime.now(timezone.utc)
            
            # Сохраняем попытку
            attempt = models.InvitationAttempt(
                task_id=task.id,
                account_id=account.id,
                subscriber_id=subscriber.id,
                channel_id=task.channel_id,
                status=result["status"],
                error_message=result.get("error"),
                attempted_at=attempted_at_time
            )
            db.add(attempt)
            
            # Обновляем счетчики аккаунта
            if result["status"] == "success":
                if task_account.first_invite_time is None:
                    task_account.first_invite_time = attempted_at_time  # Используем то же время
                task_account.invites_count += 1
            
            db.commit()
            
            processed_count += 1
            
            # Логирование уже выполнено в invite_subscriber_by_username_or_phone
            # Не дублируем здесь
            
            await close_client(client)
            
            # Пауза между приглашениями
            if result["status"] == "success":
                # После успешного приглашения - пауза из админки
                if task.pause_minutes > 0:
                    await asyncio.sleep(task.pause_minutes * 60)
            else:
                # После неуспешного приглашения - пауза 5 секунд
                await asyncio.sleep(5)
        
        except Exception as e:
            account_info = format_account_info(account)
            error_msg = f"Ошибка при обработке аккаунта {account_info}: {str(e)}\n{traceback.format_exc()}"
            log_to_db_with_task(error_msg, task.id, "ERROR", db, task_type="inviting")
            if client:
                await close_client(client)
            continue
    
    # Если все аккаунты достигли лимита, ставим задачу на паузу
    if all_accounts_limited:
        task.status = "paused"
        task.updated_at = datetime.now(timezone.utc)
        db.commit()
        log_to_db_with_task(
            f"Все аккаунты задачи ID={task.id} достигли лимита. Задача поставлена на паузу.",
            task.id,
            "INFO",
            db,
            task_type="inviting"
        )
    
    return {
        "success": True,
        "message": f"Обработано приглашений: {processed_count}",
        "processed_count": processed_count
    }
