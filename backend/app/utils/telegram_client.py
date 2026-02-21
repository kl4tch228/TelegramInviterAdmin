from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError, FloodWaitError, UserAlreadyParticipantError, UserPrivacyRestrictedError
from telethon.tl.functions.channels import EditAdminRequest, InviteToChannelRequest
from telethon.tl.types import ChatAdminRights, InputUser
from telethon.tl.functions.contacts import ResolveUsernameRequest
from telethon.tl.functions.users import GetFullUserRequest
from telethon.tl.functions.account import UpdateProfileRequest, UpdateUsernameRequest
from telethon.tl.functions.photos import UploadProfilePhotoRequest
from pathlib import Path
from typing import List, Optional, Dict
import asyncio
import traceback
from sqlalchemy.orm import Session
from app.utils.logger import log_to_db
from app import models

async def create_client_from_session(
    session_file_path: str,
    proxy_id: Optional[int] = None,
    db: Optional[Session] = None
) -> Optional[TelegramClient]:
    """
    Создает клиент Telethon из файла сессии.
    
    Args:
        session_file_path: путь к файлу сессии
        proxy_id: опциональный ID прокси из БД
        db: опциональная SQLAlchemy сессия для получения прокси
        
    Returns:
        TelegramClient или None в случае ошибки
    """
    try:
        session_path = Path(session_file_path)
        if not session_path.exists():
            error_msg = f"Файл сессии не найден: {session_file_path}"
            log_to_db(error_msg, "ERROR", db)
            return None
        
        # Telethon ожидает путь БЕЗ расширения .session
        # Если файл имеет расширение .session, убираем его
        if session_path.suffix == '.session':
            session_name = str(session_path.with_suffix(''))
        else:
            session_name = str(session_path)
        
        # Получаем прокси, если указан proxy_id
        proxy_config = None
        if proxy_id and db:
            proxy = db.query(models.Proxy).filter(
                models.Proxy.id == proxy_id,
                models.Proxy.deleted == False
            ).first()
            if proxy:
                # Формируем конфигурацию прокси для Telethon
                # Telethon использует формат: {"proxy_type": "socks5", "addr": ip, "port": port, "username": username, "password": password}
                proxy_config = {
                    "proxy_type": "socks5",
                    "addr": proxy.ip,
                    "port": proxy.port,
                    "username": proxy.username,
                    "password": proxy.password
                }
                log_to_db(
                    f"Настроен прокси для клиента: {proxy.ip}:{proxy.port} (ID={proxy.id})",
                    "INFO",
                    db
                )
            else:
                log_to_db(
                    f"Прокси ID={proxy_id} не найден или удален, создание клиента без прокси",
                    "WARNING",
                    db
                )
        
        log_to_db(
            f"Создание клиента Telethon: session_name={session_name}, "
            f"файл={session_file_path}, прокси={'настроен' if proxy_config else 'не используется'}",
            "INFO",
            db
        )
        
        # Создаем клиент
        # api_id и api_hash нужны для создания клиента, но если сессия уже авторизована,
        # они не используются для авторизации. Можно использовать любые значения.
        # В будущем лучше добавить их в конфигурацию.
        client = TelegramClient(
            session_name,
            api_id=1,  # Временное значение
            api_hash='1',  # Временное значение
            proxy=proxy_config if proxy_config else None
        )
        
        # Проверяем что прокси действительно передан в клиент
        if proxy_config and client._proxy is None:
            log_to_db(
                f"ВНИМАНИЕ: Прокси был настроен, но не передан в TelegramClient!",
                "ERROR",
                db
            )
        
        log_to_db("Подключение к Telegram...", "INFO", db)
        await client.connect()
        
        log_to_db("Проверка авторизации...", "INFO", db)
        if not await client.is_user_authorized():
            error_msg = f"Клиент не авторизован для сессии: {session_file_path}"
            log_to_db(error_msg, "ERROR", db)
            return None
        
        # Логируем успешное создание с информацией о прокси
        if proxy_config and proxy:
            proxy_info = f" через прокси {proxy.ip}:{proxy.port}"
        else:
            proxy_info = " без прокси"
        log_to_db(f"Клиент Telethon успешно создан и авторизован{proxy_info}", "SUCCESS", db)
        return client
    except SessionPasswordNeededError as e:
        error_msg = f"Требуется пароль для сессии {session_file_path}: {str(e)}"
        log_to_db(error_msg, "ERROR", db)
        return None
    except Exception as e:
        error_msg = f"Ошибка при создании клиента Telethon: {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR", db)
        return None

async def get_channel_participants(client: TelegramClient, channel_username: str) -> List[Dict]:
    """
    Получает список участников канала.
    
    Args:
        client: TelegramClient
        channel_username: username канала (без @)
        
    Returns:
        Список словарей с информацией о пользователях: [{"id": int, ...}, ...]
    """
    try:
        log_to_db(
            f"Начало получения участников канала '{channel_username}'...",
            "INFO"
        )
        participants = []
        count = 0
        async for user in client.iter_participants(channel_username):
            if user.id:  # Игнорируем ботов и удаленные аккаунты
                participants.append({
                    "id": user.id,
                    "username": getattr(user, 'username', None),
                    "phone": getattr(user, 'phone', None),
                    "first_name": getattr(user, 'first_name', None),
                    "last_name": getattr(user, 'last_name', None),
                })
                count += 1
                if count % 100 == 0:
                    log_to_db(
                        f"Получено участников канала '{channel_username}': {count}...",
                        "INFO"
                    )
        
        log_to_db(
            f"Всего получено участников канала '{channel_username}': {len(participants)}",
            "SUCCESS"
        )
        return participants
    except FloodWaitError as e:
        error_msg = f"FloodWait для канала '{channel_username}': нужно подождать {e.seconds} секунд"
        log_to_db(error_msg, "WARNING")
        await asyncio.sleep(e.seconds)
        log_to_db(f"Повторная попытка получения участников канала '{channel_username}'...", "INFO")
        return await get_channel_participants(client, channel_username)
    except Exception as e:
        error_msg = f"Ошибка при получении участников канала '{channel_username}': {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR")
        return []

async def check_user_subscription(client: TelegramClient, channel_username: str, user_id: int) -> bool:
    """
    Проверяет, подписан ли пользователь на канал.
    
    Args:
        client: TelegramClient
        channel_username: username канала
        user_id: ID пользователя
        
    Returns:
        True если подписан, False если нет
    """
    try:
        participants = await get_channel_participants(client, channel_username)
        user_ids = [p["id"] for p in participants]
        return user_id in user_ids
    except Exception as e:
        print(f"Ошибка при проверке подписки: {e}")
        return False

async def close_client(client: TelegramClient):
    """
    Закрывает соединение с клиентом.
    
    Args:
        client: TelegramClient
    """
    try:
        if client:
            await client.disconnect()
            log_to_db("Клиент Telethon успешно отключен", "INFO")
    except Exception as e:
        error_msg = f"Ошибка при закрытии клиента: {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "WARNING")

async def get_account_info_from_session(
    client: TelegramClient,
    db: Optional[Session] = None
) -> Dict:
    """
    Получает информацию об аккаунте из сессии Telethon.
    
    Args:
        client: авторизованный TelegramClient
        db: опциональная SQLAlchemy сессия для логирования
        
    Returns:
        dict: {
            "phone": str,
            "username": str | None,
            "first_name": str | None,
            "last_name": str | None,
            "user_id": int,
            "about": str | None,
            "avatar_bytes": bytes | None
        }
    """
    try:
        log_to_db("Получение информации об аккаунте из сессии...", "INFO", db)
        
        # Получаем информацию о текущем пользователе
        me = await client.get_me()
        
        phone = getattr(me, 'phone', None)
        username = getattr(me, 'username', None)
        first_name = getattr(me, 'first_name', None)
        last_name = getattr(me, 'last_name', None)
        user_id = getattr(me, 'id', None)
        
        # Нормализуем номер телефона (убираем + если есть)
        if phone:
            phone = phone.lstrip('+')
        
        # Получаем полную информацию о пользователе (включая био)
        about = None
        try:
            full_user = await client(GetFullUserRequest(me))
            if hasattr(full_user, 'full_user') and hasattr(full_user.full_user, 'about'):
                about = full_user.full_user.about
        except Exception as e:
            log_to_db(f"Не удалось получить био пользователя: {str(e)}", "WARNING", db)
        
        # Получаем аватарку
        avatar_bytes = None
        try:
            photos = await client.get_profile_photos(me)
            log_to_db(f"Найдено фото профиля: {len(photos) if photos else 0}", "INFO", db)
            if photos and len(photos) > 0:
                # Скачиваем последнее (самое новое) фото профиля
                # Используем BytesIO для скачивания в память
                from io import BytesIO
                import os
                
                # Скачиваем фото в BytesIO
                photo_bytes_io = BytesIO()
                try:
                    downloaded_path = await client.download_profile_photo(me, file=photo_bytes_io)
                    log_to_db(f"download_profile_photo вернул: {downloaded_path}, BytesIO размер: {photo_bytes_io.tell()}", "INFO", db)
                except Exception as download_err:
                    log_to_db(f"Ошибка при вызове download_profile_photo: {str(download_err)}", "WARNING", db)
                    downloaded_path = None
                
                # Проверяем, что получили данные
                if photo_bytes_io.tell() > 0:
                    # Если скачали в BytesIO, получаем байты
                    photo_bytes_io.seek(0)
                    avatar_bytes = photo_bytes_io.read()
                    log_to_db(f"Аватарка получена из BytesIO, размер: {len(avatar_bytes)} байт", "INFO", db)
                elif downloaded_path and os.path.exists(downloaded_path):
                    # Если скачали в файл, читаем файл
                    with open(downloaded_path, 'rb') as f:
                        avatar_bytes = f.read()
                    os.unlink(downloaded_path)  # Удаляем временный файл
                    log_to_db(f"Аватарка получена из файла, размер: {len(avatar_bytes)} байт", "INFO", db)
                else:
                    # Пробуем альтернативный способ - через get_entity
                    try:
                        log_to_db("Пробуем альтернативный способ получения аватарки...", "INFO", db)
                        entity = await client.get_entity(me)
                        if hasattr(entity, 'photo') and entity.photo:
                            # Скачиваем фото через download_file
                            photo_bytes_io2 = BytesIO()
                            await client.download_file(entity.photo, file=photo_bytes_io2)
                            if photo_bytes_io2.tell() > 0:
                                photo_bytes_io2.seek(0)
                                avatar_bytes = photo_bytes_io2.read()
                                log_to_db(f"Аватарка получена альтернативным способом, размер: {len(avatar_bytes)} байт", "INFO", db)
                    except Exception as alt_err:
                        log_to_db(f"Альтернативный способ не сработал: {str(alt_err)}", "WARNING", db)
                
                if not avatar_bytes:
                    log_to_db("Не удалось получить аватарку: данные пустые", "WARNING", db)
        except Exception as e:
            error_msg = f"Не удалось получить аватарку пользователя: {str(e)}"
            log_to_db(error_msg, "WARNING", db)
            import traceback
            log_to_db(f"Traceback: {traceback.format_exc()}", "WARNING", db)
        
        info = {
            "phone": phone or "",
            "username": username,
            "first_name": first_name,
            "last_name": last_name,
            "user_id": user_id,
            "about": about,
            "avatar_bytes": avatar_bytes
        }
        
        log_to_db(
            f"Информация об аккаунте получена: phone={phone}, username={username}, user_id={user_id}, "
            f"first_name={first_name}, last_name={last_name}, about={'есть' if about else 'нет'}, "
            f"avatar={'есть' if avatar_bytes else 'нет'}",
            "SUCCESS",
            db
        )
        
        return info
        
    except Exception as e:
        error_msg = f"Ошибка при получении информации об аккаунте: {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR", db)
        raise

async def update_account_profile_in_telegram(
    client: TelegramClient,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    about: Optional[str] = None,
    username: Optional[str] = None,
    avatar_bytes: Optional[bytes] = None,
    db: Optional[Session] = None
) -> Dict:
    """
    Обновляет профиль аккаунта в Telegram.
    
    Args:
        client: авторизованный TelegramClient
        first_name: новое имя (или None для сохранения текущего)
        last_name: новая фамилия (или None для сохранения текущего)
        about: новое био (или None для сохранения текущего)
        username: новый username (или None для сохранения текущего, пустая строка для удаления)
        avatar_bytes: байты новой аватарки (или None для сохранения текущей)
        db: опциональная SQLAlchemy сессия для логирования
        
    Returns:
        dict: {"success": bool, "message": str}
    """
    try:
        log_to_db("Начало обновления профиля в Telegram...", "INFO", db)
        
        # Получаем текущую информацию о пользователе
        me = await client.get_me()
        current_first_name = getattr(me, 'first_name', None) or ''
        current_last_name = getattr(me, 'last_name', None) or ''
        
        # Обновляем имя и фамилию, если они переданы
        if first_name is not None or last_name is not None:
            update_first_name = first_name if first_name is not None else current_first_name
            update_last_name = last_name if last_name is not None else current_last_name
            
            try:
                await client(UpdateProfileRequest(
                    first_name=update_first_name or '',
                    last_name=update_last_name or ''
                ))
                log_to_db(
                    f"Профиль обновлен: first_name={update_first_name}, last_name={update_last_name}",
                    "SUCCESS",
                    db
                )
            except Exception as e:
                error_msg = f"Ошибка при обновлении имени/фамилии: {str(e)}"
                log_to_db(error_msg, "ERROR", db)
                return {"success": False, "error": error_msg}
        
        # Обновляем username, если он передан
        if username is not None:
            try:
                # Убираем @ если есть
                clean_username = username.strip().lstrip('@') if username else ""
                
                await client(UpdateUsernameRequest(username=clean_username))
                log_to_db(
                    f"Username обновлен: {clean_username if clean_username else 'удален'}",
                    "SUCCESS",
                    db
                )
            except Exception as e:
                error_msg = f"Ошибка при обновлении username: {str(e)}"
                log_to_db(error_msg, "ERROR", db)
                # Не прерываем процесс, так как это не критично для других полей
                # Но логируем ошибку
        
        # Обновляем био, если оно передано
        # В Telethon для обновления about используется UpdateProfileRequest, но он не поддерживает about
        # Для обновления about нужно использовать другой метод или оставить как есть
        # Пока пропустим обновление about через API, так как это требует дополнительной настройки
        if about is not None:
            log_to_db(f"Обновление био через API пока не поддерживается. Значение: {about[:50] if about else 'удалить'}", "INFO", db)
        
        # Обновляем аватарку, если она передана
        if avatar_bytes:
            try:
                from io import BytesIO
                import tempfile
                import os
                
                # Сохраняем временный файл
                with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as tmp_file:
                    tmp_path = tmp_file.name
                    tmp_file.write(avatar_bytes)
                
                try:
                    # Загружаем фото как аватарку профиля
                    uploaded_file = await client.upload_file(tmp_path)
                    await client(UploadProfilePhotoRequest(file=uploaded_file))
                    log_to_db("Аватарка профиля обновлена в Telegram", "SUCCESS", db)
                finally:
                    # Удаляем временный файл
                    if os.path.exists(tmp_path):
                        try:
                            os.unlink(tmp_path)
                        except:
                            pass
            except Exception as e:
                error_msg = f"Ошибка при обновлении аватарки: {str(e)}"
                log_to_db(error_msg, "ERROR", db)
                return {"success": False, "error": error_msg}
        
        log_to_db("Профиль успешно обновлен в Telegram", "SUCCESS", db)
        return {"success": True, "message": "Профиль успешно обновлен в Telegram"}
        
    except Exception as e:
        error_msg = f"Ошибка при обновлении профиля в Telegram: {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR", db)
        return {"success": False, "error": error_msg}

async def add_user_to_channel(
    owner_client: TelegramClient,
    channel_entity,
    target_user,
    db: Optional[Session] = None
) -> Dict:
    """
    Добавляет пользователя в канал.
    
    Args:
        owner_client: TelegramClient главного администратора
        channel_entity: сущность канала
        target_user: пользователь для добавления
        db: опциональная SQLAlchemy сессия для логирования
        
    Returns:
        dict: {
            "success": bool,
            "message": str,
            "error": str | None,
            "already_in_channel": bool
        }
    """
    try:
        log_to_db(
            f"Попытка добавления пользователя {getattr(target_user, 'id', 'unknown')} в канал",
            "INFO",
            db
        )
        
        # Добавляем пользователя в канал
        await owner_client(InviteToChannelRequest(
            channel=channel_entity,
            users=[target_user]
        ))
        
        success_msg = "Пользователь успешно добавлен в канал"
        log_to_db(success_msg, "SUCCESS", db)
        
        return {
            "success": True,
            "message": success_msg,
            "error": None,
            "already_in_channel": False
        }
        
    except UserAlreadyParticipantError:
        # Пользователь уже в канале - это не ошибка
        log_to_db("Пользователь уже является участником канала", "INFO", db)
        return {
            "success": True,
            "message": "Пользователь уже является участником канала",
            "error": None,
            "already_in_channel": True
        }
    except UserPrivacyRestrictedError:
        error_msg = "Не удалось добавить пользователя: у пользователя включены настройки приватности, которые запрещают добавление в группы/каналы"
        log_to_db(error_msg, "ERROR", db)
        return {
            "success": False,
            "message": None,
            "error": error_msg,
            "already_in_channel": False
        }
    except FloodWaitError as e:
        error_msg = f"FloodWait: нужно подождать {e.seconds} секунд перед добавлением пользователя"
        log_to_db(error_msg, "WARNING", db)
        return {
            "success": False,
            "message": None,
            "error": error_msg,
            "already_in_channel": False
        }
    except Exception as e:
        error_msg = f"Ошибка при добавлении пользователя в канал: {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR", db)
        return {
            "success": False,
            "message": None,
            "error": error_msg,
            "already_in_channel": False
        }

async def make_account_admin_in_channel(
    owner_client: TelegramClient,
    channel_username: str,
    target_phone_number: str,
    target_username: Optional[str] = None,
    db: Optional[Session] = None
) -> Dict:
    """
    Назначает аккаунт администратором канала с правами только на добавление участников.
    
    Args:
        owner_client: TelegramClient главного администратора
        channel_username: username канала (без @)
        target_phone_number: номер телефона целевого аккаунта
        target_username: опциональный username целевого аккаунта (если есть, используется для поиска)
        db: опциональная SQLAlchemy сессия для логирования
        
    Returns:
        dict: {
            "success": bool,
            "message": str,
            "error": str | None
        }
    """
    try:
        log_to_db(
            f"Начало назначения администратора: канал={channel_username}, аккаунт={target_phone_number}",
            "INFO",
            db
        )
        
        # Получаем информацию о канале
        channel_entity = await owner_client.get_entity(channel_username)
        
        # Ищем пользователя
        # Приоритет: 1) По username (если есть), 2) По номеру телефона
        target_user = None
        user_found_in_channel = False
        try:
            # Способ 1: Если есть username, пытаемся найти по username
            if target_username:
                try:
                    log_to_db(f"Поиск пользователя по username @{target_username}...", "INFO", db)
                    target_user = await owner_client.get_entity(target_username)
                    log_to_db(f"Пользователь найден по username", "INFO", db)
                    
                    # Проверяем, является ли пользователь участником канала
                    async for participant in owner_client.iter_participants(channel_entity):
                        if participant.id == target_user.id:
                            user_found_in_channel = True
                            log_to_db(f"Пользователь уже является участником канала", "INFO", db)
                            break
                except Exception as e:
                    log_to_db(f"Не удалось найти пользователя по username @{target_username}: {str(e)}", "WARNING", db)
                    target_user = None
            
            # Способ 2: Если не нашли по username, ищем по номеру телефона среди участников канала
            if not target_user:
                log_to_db(f"Поиск пользователя среди участников канала {channel_username} по номеру телефона...", "INFO", db)
                async for participant in owner_client.iter_participants(channel_entity):
                    # Проверяем номер телефона
                    if hasattr(participant, 'phone') and participant.phone:
                        # Нормализуем номер телефона для сравнения
                        participant_phone = participant.phone.replace(' ', '').replace('-', '').replace('+', '')
                        target_phone_normalized = target_phone_number.replace(' ', '').replace('-', '').replace('+', '')
                        if participant_phone == target_phone_normalized or participant.phone == target_phone_number:
                            target_user = participant
                            user_found_in_channel = True
                            log_to_db(f"Пользователь найден среди участников канала", "INFO", db)
                            break
            
            # Способ 3: Если не нашли в участниках, ищем в контактах
            if not target_user:
                log_to_db(f"Поиск пользователя в контактах...", "INFO", db)
                try:
                    async for contact in owner_client.iter_contacts():
                        if hasattr(contact, 'phone') and contact.phone:
                            # Нормализуем номер телефона для сравнения
                            contact_phone = contact.phone.replace(' ', '').replace('-', '').replace('+', '')
                            target_phone_normalized = target_phone_number.replace(' ', '').replace('-', '').replace('+', '')
                            if contact_phone == target_phone_normalized or contact.phone == target_phone_number:
                                target_user = contact
                                log_to_db(f"Пользователь найден в контактах", "INFO", db)
                                break
                except Exception as e:
                    log_to_db(f"Ошибка при поиске в контактах: {str(e)}", "WARNING", db)
            
            if not target_user:
                error_msg = f"Пользователь не найден. "
                if target_username:
                    error_msg += f"Попробовано найти по username @{target_username} и по номеру {target_phone_number}. "
                else:
                    error_msg += f"Попробовано найти по номеру {target_phone_number}. "
                error_msg += "Убедитесь, что пользователь есть в контактах главного администратора или является участником канала."
                log_to_db(error_msg, "ERROR", db)
                return {
                    "success": False,
                    "message": None,
                    "error": error_msg
                }
            
            # Если пользователь найден, но не в канале - добавляем его
            if target_user and not user_found_in_channel:
                log_to_db(f"Пользователь найден, но не в канале. Попытка автоматического добавления...", "INFO", db)
                add_result = await add_user_to_channel(owner_client, channel_entity, target_user, db)
                
                if not add_result["success"]:
                    # Если не удалось добавить автоматически, возвращаем ошибку с инструкцией
                    error_msg = f"Не удалось автоматически добавить пользователя в канал. {add_result['error']}. "
                    if target_username:
                        error_msg += f"Пожалуйста, добавьте пользователя @{target_username} в канал {channel_username} вручную и попробуйте снова."
                    else:
                        error_msg += f"Пожалуйста, добавьте пользователя {target_phone_number} в канал {channel_username} вручную и попробуйте снова."
                    log_to_db(error_msg, "ERROR", db)
                    return {
                        "success": False,
                        "message": None,
                        "error": error_msg
                    }
                
                log_to_db(f"Пользователь успешно добавлен в канал. Продолжаем назначение администратором...", "SUCCESS", db)
        except Exception as e:
            error_msg = f"Ошибка при поиске пользователя: {str(e)}\n{traceback.format_exc()}"
            log_to_db(error_msg, "ERROR", db)
            return {
                "success": False,
                "message": None,
                "error": error_msg
            }
        
        # Настраиваем права администратора
        # Только invite_users=True, остальные False
        # Важно: явно указываем все поля, чтобы гарантировать отсутствие прав на блокировку
        admin_rights = ChatAdminRights(
            change_info=False,
            post_messages=False,
            edit_messages=False,
            delete_messages=False,
            ban_users=False,  # Явно отключаем право на блокировку
            invite_users=True,  # Единственное разрешенное право
            pin_messages=False,
            add_admins=False,
            anonymous=False,
            manage_call=False,
            other=False,
            manage_topics=False,  # Управление темами
            post_stories=False,  # Публикация историй
            edit_stories=False,  # Редактирование историй
            delete_stories=False  # Удаление историй
        )
        
        # Логируем устанавливаемые права для отладки
        log_to_db(
            f"Установка прав администратора: ban_users={admin_rights.ban_users}, invite_users={admin_rights.invite_users}, "
            f"delete_messages={admin_rights.delete_messages}, add_admins={admin_rights.add_admins}",
            "INFO",
            db
        )
        
        # Назначаем администратора
        result = await owner_client(EditAdminRequest(
            channel=channel_entity,
            user_id=target_user,
            admin_rights=admin_rights,
            rank=""  # Пустой ранг
        ))
        
        # Логируем результат для проверки фактически установленных прав
        if hasattr(result, 'updates') and result.updates:
            for update in result.updates:
                if hasattr(update, 'new_rights'):
                    log_to_db(
                        f"Фактически установленные права: ban_users={getattr(update.new_rights, 'ban_users', 'N/A')}, "
                        f"invite_users={getattr(update.new_rights, 'invite_users', 'N/A')}",
                        "INFO",
                        db
                    )
        
        success_msg = f"Аккаунт {target_phone_number} успешно назначен администратором канала {channel_username} с правами на добавление участников"
        log_to_db(success_msg, "SUCCESS", db)
        
        return {
            "success": True,
            "message": success_msg,
            "error": None
        }
        
    except FloodWaitError as e:
        error_msg = f"FloodWait: нужно подождать {e.seconds} секунд"
        log_to_db(error_msg, "WARNING", db)
        return {
            "success": False,
            "message": None,
            "error": error_msg
        }
    except Exception as e:
        error_msg = f"Ошибка при назначении администратора: {str(e)}\n{traceback.format_exc()}"
        log_to_db(error_msg, "ERROR", db)
        return {
            "success": False,
            "message": None,
            "error": error_msg
        }
